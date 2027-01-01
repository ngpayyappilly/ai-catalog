#!/usr/bin/env python3
"""Validate the catalog and build its generated files.

  catalog.py validate        check every item; exit 1 on any error
  catalog.py build           write marketplace.json and dist/
  catalog.py build --check   exit 1 if the committed marketplace.json is out of date
  catalog.py stale           exit 1 if any item is overdue for review

CI only calls these commands, so moving to another Git host does not change them.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
MARKETPLACE = Path(".github/plugin/marketplace.json")
PLUGIN_SCHEMAS = {
    "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
    "https://agent-plugins.org/schemas/1.1.0/plugin.schema.json",
}
KEBAB = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
CODE_SUFFIXES = {".sh", ".bash", ".ps1", ".bat", ".cmd", ".py", ".js", ".mjs", ".cjs", ".ts",
                 ".rb", ".pl", ".go", ".exe", ".dll", ".so", ".jar"}
CODE_FILES = {"mcp.json", ".mcp.json", "lsp.json", "hooks.json"}
CODE_DIRS = {"hooks", "extensions", "scripts", "bin"}
# A safety net only. Run a dedicated secret scanner on the repository as well.
SECRETS = {
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "GitHub token": re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "Azure storage key": re.compile(r"AccountKey=[A-Za-z0-9+/=]{40,}"),
    "bearer token": re.compile(r"\bBearer [A-Za-z0-9._~+/-]{30,}"),
}


class Catalog:
    def __init__(self, root):
        self.root = Path(root)
        self.errors, self.warnings, self.items, self.plugins = [], [], [], []
        self.config = self.load(self.root / "catalog.config.json") or {}
        self.schemas = {
            kind: Draft202012Validator(self.load(self.root / f"schemas/{kind}.schema.json") or {})
            for kind in ("item", "library")
        }

    # helpers -------------------------------------------------------------
    def rel(self, path):
        return path.relative_to(self.root).as_posix()

    def error(self, path, message):
        self.errors.append(f"{self.rel(path)}: {message}")

    def load(self, path):
        try:
            text = path.read_text(encoding="utf-8")
            data = json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)
        except FileNotFoundError:
            self.error(path, "file is missing")
            return None
        except (ValueError, yaml.YAMLError) as exc:
            self.error(path, f"cannot be parsed: {exc}")
            return None
        if not isinstance(data, dict):
            self.error(path, "must contain an object at the top level")
            return None
        return {k: v.isoformat() if isinstance(v, dt.date) else v for k, v in data.items()}

    def frontmatter(self, path):
        text = path.read_text(encoding="utf-8")
        match = re.match(r"---\r?\n(.*?)\r?\n---\r?\n(.*)", text, re.S)
        if not match:
            self.error(path, "needs YAML frontmatter between --- lines")
            return None, ""
        try:
            meta = yaml.safe_load(match[1])
        except yaml.YAMLError as exc:
            self.error(path, f"frontmatter cannot be parsed: {exc}")
            return None, ""
        if not isinstance(meta, dict):
            self.error(path, "frontmatter must be a set of fields")
            return None, ""
        return meta, match[2].strip()

    def metadata(self, path, kind):
        data = self.load(path)
        if data is None:
            return None
        problems = sorted(self.schemas[kind].iter_errors(data), key=str)
        for problem in problems:
            where = ".".join(map(str, problem.path)) or "file"
            self.error(path, f"{where}: {problem.message}")
        reviewed = data.get("last_reviewed")
        if isinstance(reviewed, str):
            try:
                if dt.date.fromisoformat(reviewed) > dt.date.today():
                    self.error(path, "last_reviewed is in the future")
            except ValueError:
                self.error(path, "last_reviewed must be a real date, YYYY-MM-DD")
        return None if problems else data

    def add(self, kind, name, path, meta, **extra):
        self.items.append({
            "id": f"{kind}/{name}", "type": kind, "name": name, "path": self.rel(path),
            "title": meta["title"], "owner": meta["owner"], "status": meta["status"],
            "data_classification": meta["data_classification"],
            "last_reviewed": meta.get("last_reviewed"), "tags": meta.get("tags", []), **extra,
        })

    # collection ----------------------------------------------------------
    def collect(self):
        for folder in self.folders("plugins"):
            self.plugin(folder)
        for folder in self.folders("instructions"):
            self.instruction(folder)
        for path in sorted((self.root / "libraries").glob("*.yaml")):
            meta = self.metadata(path, "library")
            if meta:
                self.add("library", path.stem, path, meta, description=meta["description"],
                         url=meta["url"], language=meta.get("language"))
        seen = set()
        for item in self.items:
            if item["id"] in seen:
                self.errors.append(f"{item['path']}: duplicate name {item['id']}")
            seen.add(item["id"])
        self.scan()
        return self

    def folders(self, name):
        base = self.root / name
        return sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []

    def plugin(self, folder):
        manifest_path = folder / "plugin.json"
        manifest = self.load(manifest_path)
        meta = self.metadata(folder / "catalog.yaml", "item")
        if manifest is None or meta is None:
            return
        name = manifest.get("name")
        if name != folder.name or not KEBAB.fullmatch(folder.name) or len(folder.name) > 64:
            self.error(manifest_path, "name must be kebab-case, at most 64 characters, and match the folder")
        if manifest.get("$schema") not in PLUGIN_SCHEMAS:
            self.error(manifest_path, "$schema must be an Agent Plugins 1.0.0 or 1.1.0 URL")
        for field in ("description", "version"):
            if not isinstance(manifest.get(field), str) or not manifest[field].strip():
                self.error(manifest_path, f"{field} is required")
        if not re.fullmatch(r"\d+\.\d+\.\d+", str(manifest.get("version"))):
            self.error(manifest_path, "version must look like 1.2.3")

        runs_code = any(self.is_code(p, folder) for p in folder.rglob("*") if p.is_file())
        if runs_code and not meta["runs_code"]:
            self.error(folder / "catalog.yaml",
                       "runs_code must be true: the plugin holds scripts, hooks, or an MCP or LSP server")
        if meta["status"] == "approved":
            if meta["runs_code"] and not meta.get("security_review"):
                self.error(folder / "catalog.yaml", "an approved plugin that runs code needs security_review")
            if not any((folder / "tests").glob("*.md")):
                self.error(folder, "an approved plugin needs at least one test in tests/")

        description, version = manifest.get("description", ""), manifest.get("version", "")
        shared = {"plugin": folder.name, "runs_code": meta["runs_code"], "version": version}
        self.add("plugin", folder.name, folder, meta, description=description, **shared)
        self.plugins.append({"name": folder.name, "source": f"./{self.rel(folder)}",
                             "description": description, "version": version,
                             "tags": meta.get("tags", []), "status": meta["status"]})

        for skill in self.folders(f"{self.rel(folder)}/skills"):
            path = skill / "SKILL.md"
            if not path.is_file():
                self.error(skill, "SKILL.md is missing")
                continue
            self.component("skill", path, skill.name, meta, shared)
        for path in sorted((folder / "com.github.copilot/agents").glob("*.agent.md")):
            self.component("agent", path, path.name.removesuffix(".agent.md"), meta, shared)

    def component(self, kind, path, name, meta, shared):
        front, body = self.frontmatter(path)
        if front is None:
            return
        description = front.get("description")
        if not isinstance(description, str) or not 0 < len(description) <= 1024:
            self.error(path, "description is required, at most 1024 characters")
            return
        if kind == "skill" and front.get("name") != name:
            self.error(path, "name must match the skill's folder")
        title = name.replace("-", " ").capitalize().replace("Rca", "RCA")
        self.add(kind, name, path, {**meta, "title": title}, description=description, body=body, **shared)

    def instruction(self, folder):
        meta = self.metadata(folder / "catalog.yaml", "item")
        path = folder / f"{folder.name}.instructions.md"
        if not path.is_file():
            self.error(path, "file is missing")
            return
        front, body = self.frontmatter(path)
        if meta is None or front is None:
            return
        if not front.get("description") or not front.get("applyTo"):
            self.error(path, "frontmatter needs description and applyTo")
            return
        self.add("instruction", folder.name, path, meta, description=str(front["description"]), body=body)

    @staticmethod
    def is_code(path, folder):
        parts = path.relative_to(folder).parts[:-1]
        return (path.name in CODE_FILES or path.suffix.lower() in CODE_SUFFIXES
                or bool(CODE_DIRS.intersection(parts)))

    def scan(self):
        for name in ("plugins", "instructions", "libraries"):
            for path in sorted((self.root / name).rglob("*")):
                if path.is_symlink():
                    self.error(path, "symbolic links are not allowed")
                elif path.is_file():
                    text = path.read_text(encoding="utf-8", errors="ignore")
                    for label, pattern in SECRETS.items():
                        if pattern.search(text):
                            self.error(path, f"possible {label}; remove it and rotate the credential")

    # outputs -------------------------------------------------------------
    def check_config(self):
        path = self.root / "catalog.config.json"
        for field in ("name", "title", "owner", "marketplace_source", "source_url", "submit_url"):
            if not self.config.get(field):
                self.error(path, f"{field} is required")
        if self.config.get("name") and not KEBAB.fullmatch(self.config["name"]):
            self.error(path, "name must be kebab-case")
        for field in ("source_url", "submit_url"):
            if self.config.get(field) and not self.config[field].startswith("https://"):
                self.error(path, f"{field} must start with https://")
        if "YOUR-ORG" in json.dumps(self.config):
            self.warnings.append("catalog.config.json: replace YOUR-ORG before you publish")

    def marketplace(self):
        # Deprecated plugins stay on the site but can no longer be newly installed.
        live = [{k: v for k, v in p.items() if k != "status"}
                for p in self.plugins if p["status"] != "deprecated"]
        data = {"name": self.config["name"], "owner": self.config["owner"],
                "metadata": {"description": self.config["title"]}, "plugins": live}
        return json.dumps(data, indent=2, ensure_ascii=False) + "\n"

    def site(self):
        public = {k: self.config[k] for k in
                  ("name", "title", "marketplace_source", "source_url", "submit_url")}
        data = {"schema_version": 1, "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                "review_days": self.config.get("review_days", 90), "config": public, "items": self.items}
        dist = self.root / "dist"
        dist.mkdir(exist_ok=True)
        (dist / "catalog.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        page = (self.root / "site/index.html").read_text(encoding="utf-8")
        # Escaping "<" stops item text from closing the script element.
        embedded = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
        page = page.replace("/*STYLE*/", (self.root / "site/style.css").read_text(encoding="utf-8"))
        page = page.replace("/*SCRIPT*/", (self.root / "site/app.js").read_text(encoding="utf-8"))
        page = page.replace("/*CATALOG*/", embedded)
        (dist / "index.html").write_text(page, encoding="utf-8")

    def stale(self):
        limit = dt.date.today() - dt.timedelta(days=self.config.get("review_days", 90))
        return [i for i in self.items if i["type"] in ("plugin", "instruction", "library")
                and i["status"] == "approved" and dt.date.fromisoformat(i["last_reviewed"]) < limit]


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate")
    commands.add_parser("build").add_argument("--check", action="store_true")
    commands.add_parser("stale")
    args = parser.parse_args(argv)

    catalog = Catalog(root).collect()
    catalog.check_config()
    for warning in catalog.warnings:
        print(f"WARNING {warning}")
    if catalog.errors:
        for error in catalog.errors:
            print(f"ERROR   {error}", file=sys.stderr)
        return 1

    if args.command == "stale":
        overdue = catalog.stale()
        for item in overdue:
            print(f"OVERDUE {item['id']} owner={item['owner']} last_reviewed={item['last_reviewed']}")
        return 1 if overdue else 0
    if args.command == "build":
        target = catalog.root / MARKETPLACE
        expected = catalog.marketplace()
        if args.check:
            if not target.is_file() or target.read_text(encoding="utf-8") != expected:
                print(f"ERROR   {MARKETPLACE} is out of date; run: python scripts/catalog.py build", file=sys.stderr)
                return 1
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(expected, encoding="utf-8")
        catalog.site()
    print(f"OK      {len(catalog.items)} items, {len(catalog.plugins)} plugins")
    return 0


if __name__ == "__main__":
    sys.exit(main())
