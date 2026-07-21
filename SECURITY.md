# Security policy

## Command execution

A CodeVouch contract can declare commands. The CLI executes them only when `--run-checks` is supplied.

Commands are executed as argument lists without a shell, which avoids normal shell expansion and pipeline behavior. This does not make untrusted commands safe: a program can still read files, access the network, modify the repository, or execute other programs.

Before running checks from an untrusted repository:

- inspect the contract;
- use a disposable container or virtual machine;
- restrict credentials and network access;
- avoid running with elevated privileges;
- review package-manager scripts and test hooks.

## Reporting vulnerabilities

Do not open a public issue for a vulnerability that could expose users. Contact the repository owner privately with:

- affected version;
- reproduction steps;
- impact;
- suggested mitigation, when known.
