"""Validate the shared VS Code configuration without installing VS Code."""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = "${workspaceFolder}"
FILES = {"settings.json", "extensions.json", "launch.json", "tasks.json", "offline.env"}
OFFLINE = {
    "MUTEX_AI_PROFILE": "offline",
    "MUTEX_AI_MODEL": "offline",
    "MUTEX_AI_ZONE": "operations",
    "MUTEX_AI_TEST_ADMIN_DSN": "",
    "MUTEX_AI_BENCHMARK": "0",
}
MAKE_TARGETS = {
    "setup",
    "sync",
    "check",
    "test",
    "smoke",
    "lint",
    "format",
    "typecheck",
    "contracts",
    "docs",
    "agent-config",
    "ide-config",
    "package",
    "changelog",
    "up",
    "migrate",
    "seed",
    "status",
    "down",
}
DEBUG_COMMANDS = {
    ("mutex_ai", ("check",)),
    ("unittest", ("discover", "-s", "tests", "-t", ".", "-p", "test_adk_a2a.py", "-v")),
    ("unittest", ("discover", "-s", "tests", "-t", ".", "-p", "test_safety.py", "-v")),
    ("unittest", ("-v", "mutex_ai.contracts.test_contracts")),
    ("unittest", ("discover", "-s", "tests", "-t", ".", "-p", "test_*.py", "-v")),
}
EXTENSIONS = {
    "ms-python.python",
    "ms-python.vscode-pylance",
    "ms-python.debugpy",
    "charliermarsh.ruff",
    "ms-azuretools.vscode-containers",
    "redhat.vscode-yaml",
    "github.vscode-pull-request-github",
    "ms-ossdata.vscode-pgsql",
    "eamodio.gitlens",
    "github.copilot",
    "github.copilot-chat",
    "editorconfig.editorconfig",
}


def validate(root=ROOT):
    errors = []

    def require(condition, message):
        if not condition:
            errors.append(message)

    def load(name):
        data = json.loads((root / ".vscode" / name).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{name}: expected JSON object")
        return data

    try:
        env_lines = [
            line
            for line in (root / ".vscode/offline.env").read_text().splitlines()
            if line.strip() and not line.startswith("#")
        ]
        require(
            sorted(env_lines)
            == sorted(f"{key}={value}" for key, value in OFFLINE.items()),
            "offline.env: expected non-secret offline defaults",
        )
        settings = load("settings.json")
        require(
            settings.get("python.defaultInterpreterPath") == WORKSPACE + "/.venv",
            "settings.json: select the locked workspace environment",
        )
        require(
            settings.get("python.envFile") == WORKSPACE + "/.vscode/offline.env",
            "settings.json: use the non-secret test environment",
        )
        require(
            settings.get("python.testing.cwd") == WORKSPACE
            and settings.get("python.testing.unittestEnabled") is True
            and settings.get("python.testing.pytestEnabled") is False
            and settings.get("python.testing.unittestArgs")
            == ["-v", "-s", "tests", "-t", ".", "-p", "test_*.py"],
            "settings.json: unittest discovery must match repository tests",
        )
        require(
            settings.get("task.allowAutomaticTasks") == "off",
            "settings.json: automatic tasks must be off",
        )
        for platform in ("linux", "osx"):
            require(
                settings.get(f"terminal.integrated.env.{platform}") == OFFLINE,
                f"settings.json: {platform} terminals need offline defaults",
            )
        python = settings.get("[python]", {})
        require(
            isinstance(python, dict)
            and python.get("editor.defaultFormatter") == "charliermarsh.ruff"
            and python.get("editor.formatOnSave") is True
            and settings.get("ruff.importStrategy") == "fromEnvironment",
            "settings.json: use Ruff from the locked environment",
        )
        recommendations = load("extensions.json").get("recommendations", [])
        require(
            isinstance(recommendations, list)
            and len(recommendations) == len(EXTENSIONS)
            and all(isinstance(item, str) for item in recommendations)
            and set(recommendations) == EXTENSIONS,
            "extensions.json: unexpected or missing recommendations",
        )

        tasks = load("tasks.json")
        require(tasks.get("version") == "2.0.0", "tasks.json: wrong version")
        require(
            tasks.get("options") == {"cwd": WORKSPACE, "env": OFFLINE},
            "tasks.json: tasks must use workspace cwd and offline environment",
        )
        require(
            set(tasks) == {"version", "options", "presentation", "tasks"},
            "tasks.json: unexpected root keys",
        )
        inventory, labels, defaults = set(), set(), {}
        makefile = (root / "Makefile").read_text()
        for task in tasks["tasks"]:
            require(isinstance(task, dict), "tasks.json: expected task object")
            label = task["label"]
            require(
                isinstance(label, str) and label not in labels,
                "tasks.json: duplicate/invalid label",
            )
            labels.add(label)
            require(
                task.get("type") == "process"
                and task.get("runOptions") == {"runOn": "default"}
                and set(task)
                <= {
                    "label",
                    "type",
                    "command",
                    "args",
                    "detail",
                    "group",
                    "problemMatcher",
                    "runOptions",
                },
                f"{label}: task must be manual, explicit and inherit offline defaults",
            )
            command, args = task["command"], task["args"]
            if command == "make" and isinstance(args, list) and len(args) == 1:
                target = args[0]
                require(
                    isinstance(target, str) and target in MAKE_TARGETS,
                    f"{label}: unsupported Make target",
                )
                if isinstance(target, str):
                    inventory.add(target)
                    require(
                        bool(
                            re.search(
                                r"(?m)^[\w -]*\b" + re.escape(target) + r"\b[\w -]*:",
                                makefile,
                            )
                        ),
                        f"{label}: Make target does not exist",
                    )
                if group := task.get("group"):
                    if group.get("isDefault") is True:
                        require(
                            group["kind"] not in defaults,
                            "tasks.json: duplicate default group",
                        )
                        defaults[group["kind"]] = target
            elif command == "uv" and args == [
                "run",
                "--locked",
                "pre-commit",
                "run",
                "--all-files",
            ]:
                inventory.add("pre-commit")
            else:
                errors.append(f"{label}: unsupported task command")
        require(
            inventory == MAKE_TARGETS | {"pre-commit"}
            and len(labels) == len(inventory),
            "tasks.json: task inventory differs from the supported workflows",
        )
        require(
            defaults == {"build": "check", "test": "test"},
            "tasks.json: defaults must be offline check and test",
        )

        launch = load("launch.json")
        require(
            set(launch) == {"version", "configurations"}
            and launch["version"] == "0.2.0",
            "launch.json: unexpected launch keys/version",
        )
        commands, names = set(), set()
        test_profiles = 0
        for config in launch["configurations"]:
            name = config["name"]
            require(
                isinstance(name, str) and name not in names,
                "launch.json: duplicate/invalid name",
            )
            names.add(name)
            require(
                config.get("type") == "debugpy"
                and config.get("request") == "launch"
                and config.get("cwd") == WORKSPACE
                and config.get("console") == "integratedTerminal"
                and config.get("envFile") == WORKSPACE + "/.vscode/offline.env"
                and config.get("env") == OFFLINE
                and set(config)
                <= {
                    "name",
                    "type",
                    "request",
                    "cwd",
                    "console",
                    "justMyCode",
                    "envFile",
                    "env",
                    "module",
                    "args",
                    "purpose",
                },
                f"{name}: use offline launch without external listeners or hooks",
            )
            if config.get("purpose") == ["debug-test"]:
                test_profiles += 1
                require(
                    "module" not in config and "args" not in config,
                    f"{name}: Test Explorer chooses the test",
                )
            else:
                command = (config["module"], tuple(config["args"]))
                require(command in DEBUG_COMMANDS, f"{name}: unsupported debug target")
                commands.add(command)
        require(
            commands == DEBUG_COMMANDS
            and test_profiles == 1
            and len(names) == len(DEBUG_COMMANDS) + 1,
            "launch.json: missing or duplicate debug profiles",
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        errors.append(f"VS Code configuration: {exc}")
    return errors


def tracked_files(root=ROOT):
    paths = subprocess.check_output(["git", "ls-files", "-z", ".vscode/"], cwd=root)
    actual = set(paths.decode().strip("\0").split("\0"))
    expected = {f".vscode/{name}" for name in FILES}
    return (
        []
        if actual == expected
        else [f"Unexpected or missing tracked IDE files: {sorted(actual ^ expected)}"]
    )


def main():
    errors = validate() + tracked_files()
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(
        "VS Code configuration valid: 20 manual tasks, 6 offline debug profiles, 12 extension recommendations"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
