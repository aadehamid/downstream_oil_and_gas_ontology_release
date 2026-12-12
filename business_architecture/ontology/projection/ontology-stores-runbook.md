# KPI Store runbook: the first run on the client sandbox

This guide takes you from the release zip to three loaded and checked stores: Databricks, Jena Fuseki on your Windows machine, and Neo4j Enterprise. Follow it from top to bottom, one step at a time. If a KPI Store release was set up on this machine before, start at the handout's "Start here" instead (`HANDOUT.md` in the release's top folder): it says which part of this guide applies. Every command in it is run by the document test, except the ones the section "What ran where" lists.

One command does the work: `python -m kpi_store.runner`. You run it three times. The first run compares the ontology with the sandbox and stops on a report. You clear the report. The second run cuts a correction version and loads every store. The third run proves that nothing is left to change.

For every later change, use `HOW-TO-UPDATE.md` in the release's top folder.

## Before you start

### What you need

- A Windows 10 or Windows 11 machine on which you may install programs.
- The release zip, `kpi-store-1.2.zip`.
- The address of the sandbox workspace, as your browser shows it when you open Databricks.
- The ID of a SQL warehouse you may use in that workspace. The sync check reads through it.
- The address of the Neo4j Enterprise server, your user name there and your password.
- The database `businessprocessarchitecturegraph` on that server. The copy never creates a database. If it is missing, ask the server's administrator for it before you start.

### The limits

The run keeps three limits. Code enforces each one.

| Limit | What enforces it |
|---|---|
| The notebook writes only to `idp_sbx.kpi_store` and `idp_sbx.tech_graph`. | `kpi_store/load_databricks.py`, the class `Gate`. Every SQL statement of the notebook passes `Gate.check`, which refuses a write outside the two schemas that `kpi_store.toml` names (`write_schemas` in `kpi_store/settings.py`). A refused statement is never sent. `kpi_store/tests/test_load_databricks.py` tests it. |
| The notebook reads only the catalogs in `kpi_store.toml`. | The same `Gate.check`. It refuses a read outside `read_catalogs`. It also allows three system schemas, which discovery needs: `system.information_schema`, `system.access` and `system.lakeflow`. |
| The Neo4j load writes only to `businessprocessarchitecturegraph`. | `kpi_store/copy_enterprise.py`. `open_target` opens every session on that one name, and the server must confirm the name. It refuses the `system` database, a missing database and an alias. `check_statement` refuses any statement that creates, alters or drops a database, a user or a role. `decide` stops when the database holds a node that does not carry the KPI Store's marks, which the paragraph below lists. `kpi_store/tests/test_copy_enterprise.py` tests it. |

The second limit names the catalogs of the sandbox's settings: `idp_sbx` and `synapse_dev`.

The third limit has one condition. The copy judges a node by the marks on it, not by who wrote it. It has no other way: a writer's mark on every node would change the graph hash that proves the copy. `OWN_RULES` in `kpi_store/copy_enterprise.py` holds the marks for each label.

| Label | A node counts as the KPI Store's when |
|---|---|
| `Resource` | It has a `uri`, its `graph` starts with the address of one of this release's modules, whatever the version, and its other labels are the projection's own. |
| `ModuleRelease` | Its `version_iri` starts with the address of one of this release's modules. |
| `Module` | Its `uri` starts with the address of one of this release's modules. |
| `LogicalModel` | Its `uri` is under a base that this release's models use, it has only the labels that the load gives, and its slug or its models are this release's. |
| `Tech` | Its `uri` is in the technical graph's own scheme, and its other labels are classes of the `technical-graph` module. |
| `EpmStoreMarker`, `LogicalModelMarker`, `TechGraphMarker` | It names this store and holds a digest. |

A node that another writer made with all the marks of one row counts as the KPI Store's, and a replace deletes it. So `businessprocessarchitecturegraph` must be a database into which no other writer puts ontology nodes of this release's shape. Any node without these marks stops the copy.

### What the run writes

| Where | What the run writes there |
|---|---|
| Databricks, schema `idp_sbx.kpi_store` | The schema and the volume `releases`, when they are missing. In the volume: the zip, a copy of `kpi_store.toml`, and one `reports` folder per run. The tables `epm_triples` and `epm_store_markers`, with a comment on each table and each column. |
| Databricks, schema `idp_sbx.tech_graph` | The schema, when it is missing. The tables `tech_graph_triples` and `tech_graph_markers`, with a comment on each table and each column. |
| Databricks, the workspace | One notebook, `kpi_store_load`, in the folder that your local settings name. One job run per runner run, named `KPI Store load` and the run's ID. |
| Your Windows machine | The folder `%USERPROFILE%\kpi-store-local`: each run's files, the Fuseki dataset and the Neo4j load's working files. |
| The local Neo4j | The database that your local settings name. **The load empties it first.** It stops, and changes nothing, when the database is the Enterprise database, or holds nodes but no marker of an earlier KPI Store load. |
| Neo4j Enterprise | Nodes and relationships in `businessprocessarchitecturegraph`, and one constraint there, `n10s_unique_uri`. |
| The release folder | Nothing, except in the cut. The cut writes the correction version and its record, and rebuilds the KPI intake pack in `kpi-intake`. |

The run writes to no table of yours and to no other schema, catalog or database. It reads no token and stores none. Databricks access outside the notebook goes through the sign-in of the Databricks command line.

## Set up the Windows machine, once

Do this section once per machine. The setup check at its end tells you what is still missing.

### Install the programs

1. Open `https://www.python.org/downloads/windows/` and download the installer of Python 3.12, 64-bit.
2. Start the installer.
3. Tick "Add python.exe to PATH". Every command in this guide starts Python with the word `python`, and neither a terminal nor the check script finds it without the tick.
4. Click "Install Now".
5. Open `https://git-scm.com/download/win`, download Git for Windows and install it with its default choices. It brings `bash.exe`, which the check script needs.
6. Open `https://adoptium.net/temurin/releases/`, choose version 21 for Windows, and install it with its default choices. Fuseki 6.2.0 and ROBOT run on Java 21.
7. Open Command Prompt and install the Databricks command line. The command is from Databricks' page "Install or update the Databricks CLI" (last updated 2026-09-11).

   ```cmd run=windows-account os=windows status-only
   winget install Databricks.DatabricksCLI
   ```

   It downloads and installs the program. The last line says that the install succeeded. On its first use on a machine, `winget` may ask you to agree to the terms of its sources. Type `Y` and press Enter.

8. Open `https://neo4j.com/download/`, download Neo4j Desktop and install it.
9. Close every terminal window. A new terminal finds the new programs.

Some of these installers ask for administrator rights. If your account has none, use the next section instead of steps 1 to 7.

### Install the programs without administrator rights

No step here asks for administrator rights. Nothing is installed for other accounts, and three programs are only unpacked into the local folder. The settings files then name them, because they are not on `PATH`.

1. Python. Open `https://www.python.org/downloads/windows/` and download the installer of Python 3.12, 64-bit. Start it.
2. On the installer's first page, tick "Add python.exe to PATH".
3. On the same page, untick the box at the bottom that installs the launcher `py.exe` for all users. In the 3.12 installer it reads "Use admin privileges when installing py.exe". The release does not use the launcher. The box is unticked because, ticked, the installer asks for administrator rights.
4. Click "Install Now". Python's page "Using Python on Windows" (Python 3.12.16 documentation, `https://docs.python.org/3.12/using/windows.html`) says of "Install Now" that you do not need to be an administrator unless you install the launcher for all users, or Windows needs an update of its C runtime library. Python goes into your user folder.
5. Git for Windows. Open `https://git-scm.com/downloads/win` and download the edition named `Portable ("thumbdrive edition")`. The page listed it for Git for Windows 2.56.1 when it was read on 2026-11-12.
6. Start the downloaded file. It asks for a folder and unpacks itself there. Give it `%USERPROFILE%\kpi-store-local\PortableGit`. It installs nothing.
7. Java. Open `https://adoptium.net/temurin/releases/` and choose version 21, Windows, x64, JDK, and the file that ends in `.zip`. Do not take the `.msi` file, which is the installer.
8. In File Explorer, right-click the zip, choose "Extract All" and give `%USERPROFILE%\kpi-store-local` as the folder. A folder such as `jdk-21.0.13+9` appears. Rename it to `jdk-21`. Adoptium's page "Archive Installation" (`https://adoptium.net/installation/archives/`, read 2026-11-12) describes the zip.
9. The Databricks command line. Open `https://github.com/databricks/cli/releases`, and under "Assets" of the release marked "Latest" download `databricks_cli_` and the version and `_windows_amd64.zip`. Databricks' page "Install or update the Databricks CLI" (last updated 2026-09-11) calls this the source installation.
10. Extract that zip into `%USERPROFILE%\kpi-store-local\databricks-cli`. The folder then holds `databricks.exe`.
11. Open `https://neo4j.com/download/`, download Neo4j Desktop and install it. If it is already on the machine, as version 2025.06.2 can be, skip this step.

When you write `stores.toml` in "Write the two settings files", set three more lines, so that every command finds the three unpacked programs:

```toml parse
[databricks]
cli = "databricks-cli/databricks.exe"

[fuseki]
java = "jdk-21/bin/java.exe"

[tools]
bash = "PortableGit/bin/bash.exe"
```

Each line is already in the example file with an empty value. A path without a drive starts at the folder of `stores.toml`, which is the local folder. The `java` line serves Fuseki, ROBOT and the setup check. The `bash` line serves the check script, which the runner starts. The `cli` line serves the setup check and the runner.

The sign-in command of "Sign in to Databricks" is then not on `PATH`. Start it with its path and PowerShell's call operator, `& "$HOME\kpi-store-local\databricks-cli\databricks.exe"`, in place of the word `databricks`. Git is not on `PATH` either: run the guide's `git` commands in Git Bash, which you start by double-clicking `git-bash.exe` in `%USERPROFILE%\kpi-store-local\PortableGit`. It opens in that folder, so first go to the release folder with `cd "$USERPROFILE/kpi-store"`.

The Windows test job runs this guide's chain this way. Its Java and its Databricks command line come from these two zips and are named in the settings. No other Java is on its `PATH`, and its folders lie in a temporary folder. It uses the Git for Windows that its machine already has, so the portable edition and the Python installer are not proven there.

### Where the folders are

Everything of this guide lies in your user folder, `C:\Users\` and your user name. An account without administrator rights may write there, and often not at the top of `C:`. This guide writes `%USERPROFILE%` for that folder. Type `%USERPROFILE%` into the address bar of File Explorer to open it. A PowerShell command writes the same folder as `$HOME\`, as in `cd $HOME\kpi-store`.

| Folder | What it holds |
|---|---|
| `%USERPROFILE%\kpi-store` | The release folder: the unpacked zip, kept in Git. |
| `%USERPROFILE%\kpi-store-local` | The local folder: your two settings files, the downloaded jars, and everything the runs write. |
| `%USERPROFILE%\kpi-store-venv` | A Python virtual environment, if you use one. |

Do not put these folders into a folder that OneDrive or another sync program copies, such as `Documents` or `Desktop`. Any other short path that you may write to works as well. Then write your paths wherever this guide writes these.

### Unpack the release

1. In File Explorer, right-click `kpi-store-1.2.zip` and choose "Extract All".
2. As the folder, type the path of your user folder and `\kpi-store`, such as `C:\Users\<your user name>\kpi-store`. Click "Extract".
3. Check that `%USERPROFILE%\kpi-store\README.md` exists. If the files lie one folder deeper, move them up, so that `README.md` lies in `kpi-store` itself.

This guide calls that folder the release folder.

### Keep the release folder in Git

Put the release folder into Git before you change anything in it. Every later change then shows against the release as shipped, and the cut tool commits and tags each correction.

1. Open PowerShell and go to the release folder.
2. Make the repository and commit the release as it was unpacked. The two `git config` lines give the commits of this folder a name. Write your own name and address in them. Leave them out if Git on this machine already knows you.

   ```powershell run=release-copy status-only
   git init
   git config user.name "KPI Store operator"
   git config user.email "kpi-store-operator@example.invalid"
   git add -A
   git commit -m "KPI Store 1.2 as shipped"
   ```

   The last lines name the commit and count the files.

Three rules keep the folder and the zip right:

- **The runner zips what Git tracks.** In a Git folder the zip holds exactly the files that Git tracks. In a plain folder, one with no `.git` folder, it holds every file except caches. `scripts/check-git-copy.sh` proves on the release that both give the same zip, and the test job runs it on Linux and on Windows.
- **Commit only the release's files and your changes to them.** Keep a Python virtual environment outside the release folder. Do not run `uv init` there, and do not commit the project files of a tool, such as `pyproject.toml`, `uv.lock` or `.python-version`: they would travel in the zip. On the first real run such files were committed in the release folder, and the zip held 928 files where the release had 926.
- **Commit your changes before a run.** The cut refuses a Git folder that holds a change which is not committed, and names the files. A run that does not cut can still load what you changed, and the commit after its record ("Record the load's report in the release folder") should hold the record only.

The release brings two files for Git. `.gitattributes` keeps the line ends of text files the same on every system, so keep it. `.gitignore` leaves out what Python leaves behind, such as `__pycache__` folders.

### Replace the release with a newer zip

A newer zip of the release replaces the release folder. Your settings, your jars and your virtual environment stay.

This is for a release folder that holds no change of your own. When it holds changes, such as a module or a KPI that you applied, upgrade its tools instead with `python -m kpi_store.upgrade`, as `HOW-TO-UPDATE.md`, "Upgrade the tools from a newer release", says. The upgrade keeps your changes, and a content file you never changed takes the new release's version.

1. Rename the old release folder, for example from `kpi-store` to `kpi-store-old`. Its `.git` folder goes with it, and so does its history.
2. Unpack the new zip under the old folder's name, such as `%USERPROFILE%\kpi-store`, as in "Unpack the release".
3. Run the Git commands of "Keep the release folder in Git" in the new folder.
4. Leave the local folder, the virtual environment and `KPI_STORE_LOCAL` as they are. If the old folder held a correction that the new zip does not hold, read "The release folder" under "How to undo" first: the stores then read `behind` until you load them again. If the run folder holds a folder `pending`, rename it to `pending-old-` and today's date and time, such as `pending-old-2026-11-23-1430`. The run folder is the one that `run_folder` names in your local settings file, by default `%USERPROFILE%\kpi-store-local\runs`. The folder `pending` holds a report of the old release that was never cut: this release refuses a report of another release, and the next run makes a new one.
5. Run the setup check, then the run.

### Make the local folder and fetch three files

The local folder holds your settings, with a password, and everything the runs write. It must stay outside the release folder. Every command refuses a settings file inside the release folder.

1. In File Explorer, make the folder `%USERPROFILE%\kpi-store-local`.
2. Download each file below with your browser and save it in `%USERPROFILE%\kpi-store-local` under the name shown.

| Save as | Download from | SHA-256 |
|---|---|---|
| `jena-fuseki-server-6.2.0.jar` | `https://repo1.maven.org/maven2/org/apache/jena/jena-fuseki-server/6.2.0/jena-fuseki-server-6.2.0.jar` | `2c92c598e65ab69d99820052e05f4277ed1d77980a8845f87545ad35b71a76ee` |
| `robot.jar` (ROBOT 1.9.10) | `https://github.com/ontodev/robot/releases/download/v1.9.10/robot.jar` | `16a73c074f3df359a7338a84b4e0788785fe06117f931bb9796e9619ea776105` |
| `neosemantics-2025.06.1.jar` (n10s) | `https://github.com/neo4j-labs/neosemantics/releases/download/2025.06.1/neosemantics-2025.06.1.jar` | `4c461087e08405c7cb472ecfefc043e9e8ed93628ed74988e4fda1f1bac54b3e` |
| `apoc-2025.06.2-core.jar` (APOC) | `https://github.com/neo4j/apoc/releases/download/2025.06.2/apoc-2025.06.2-core.jar` | `4df40cea7444ea193d08f8a679aa998c498196fe149c8c02badb998f1c9580fb` |

You do not compare the checksums by hand. The setup check does it and fails on a file that differs.

### Install the Python packages

1. Open PowerShell.
2. Install the packages at the versions the release was tested with. The list is `PACKAGES` in `kpi_store/setup_check.py`, plus `uv`, which the check script uses.

   ```powershell run=scratch os=windows status-only
   python -m pip install rdflib==7.6.0 pyshacl==0.40.2 owlrl==7.6.2 pyoxigraph==0.5.13 neo4j==6.4.1 databricks-sdk==0.164.0 sqlglot==30.31.0 pyyaml==6.0.3 openpyxl==3.1.5 uv
   ```

   The last line starts with `Successfully installed` and names the packages.

   The check step of the run needs more packages for its tests, such as `pytest`. It does not install them into Python. On its first run it downloads them through `uv` from `pypi.org`, at the versions `scripts/check.sh` names, into `uv`'s cache folder in your user profile (`%LOCALAPPDATA%\uv\cache`), so the machine must reach `pypi.org` then.

3. Check which Python the word `python` starts. Every command in this guide starts Python with `python`.

   ```powershell run=scratch status-only
   python -c "import sys; print(sys.executable)"
   ```

   It prints the path of `python.exe`. Three cases need a fix:

   - **The Microsoft Store opens, or `python` is not found.** The tick "Add python.exe to PATH" was missed. Start the Python installer again, choose "Modify", and tick "Add Python to environment variables". Then open a new terminal.
   - **The machine has more than one Python, and the path is not the one that holds the packages.** Make a virtual environment of the Python you want, outside the release folder, such as `kpi-store-venv` in your user folder, and activate it. Then `python` is that environment's Python. Install the packages of step 2 into it.
   - **You work in a virtual environment.** Activate it in every new terminal, before the first command. An environment that `uv` made has no `pip`: install the packages with `uv pip install` and the list of step 2.

### What Windows itself needs

The Windows test job proved each point below on Windows Server 2025 with Python 3.12 and Java 21.

| Topic | What you need to do |
|---|---|
| `python3` | Nothing. The check script takes the first of `python3`, `python` and `py` that runs and is 3.11 or later. |
| Text encoding | Nothing. The code names UTF-8 in every file it reads or writes. One gap is left: a script that you run by hand, with its output sent to a file, can fail on a character outside the Windows code page. The runner does not do that. |
| Where to run the check script | In Git Bash, or through the runner. In PowerShell or Command Prompt, the plain word `bash` starts the launcher of the Linux subsystem, not Git Bash. The runner finds Git Bash by itself. |
| Java | Version 21 or later. The setup check fails on an older one. |
| Long paths | Nothing. The longest path in the release has 95 characters, and the check passed under a folder path of 80 characters. |
| Rights | No administrator rights for any command of this guide. `setx` writes your own account's settings and needs none. Some installers ask for them, and "Install the programs without administrator rights" is the way without. The Windows test job proved that the chain runs with Java and the Databricks command line unpacked from their zips, named in the settings and not on `PATH`, and with its folders in a temporary folder. No test ran the Python installer, the portable Git for Windows or Neo4j Desktop. |
| Symbolic links | Nothing. An account without administrator rights cannot make one unless Windows has Developer Mode on. The check script's tests that need a link are then counted as skipped. The test job `check (no links, no py)` imitates this: its account is an administrator, so the job makes Python's link call fail the way Windows refuses it. A real account without the right has not run the check script since that fix. |
| The `py` launcher | Nothing. No command of this guide or of the other documents starts it, and no line that the code prints names it. Every command starts Python with `python`, so a Python from a virtual environment or from `uv`, which has no launcher, runs them all. The check script still tries `py` last, after `python3` and `python`, for a machine where only the launcher is on `PATH`. The same test job runs the check script with every `py` taken off `PATH`. |
| Fuseki | Nothing. The runner starts Fuseki detached, so it lives on after the command ends. A server that you start yourself in a console window ends when you close the window. |
| The local folder | Keep `%USERPROFILE%\kpi-store-local` private to your account. The Neo4j load writes a login file into the run's folder, and on Windows that file gets the folder's permissions. |
| Git | Keep the release folder in Git, as "Keep the release folder in Git" says, and keep the file `.gitattributes`. Without it, Git for Windows checks text files out with other line ends, and the packages' hashes differ. |

### Set up the local Neo4j

The local Neo4j checks the graph before anything goes to Enterprise. It needs two plugins that Enterprise does not have.

**The load empties the local database every time.** Make a new instance for the KPI Store. Do not use one that holds other work. The load checks the database before it empties anything. When the database is the Enterprise database, or holds nodes but no marker of an earlier KPI Store load, the load stops and changes nothing.

1. Open Neo4j Desktop.
2. Create a local instance. Choose version `2025.06.2`, and choose a password. Note the password.
3. On the instance's menu, choose "Open folder", then open the folder `plugins`. Note its path.
4. Copy `neosemantics-2025.06.1.jar` and `apoc-2025.06.2-core.jar` from `%USERPROFILE%\kpi-store-local` into that `plugins` folder.
5. On the instance's menu, open `neo4j.conf`.
6. Add this line at the end of the file and save it.

   ```ini parse
   dbms.security.procedures.unrestricted=apoc.*,n10s.*
   ```

7. Start the instance. If it was running, stop it and start it again.

### Write the two settings files

The release has an example of each file. Copy both, then change only the lines the steps name.

1. In File Explorer, copy `%USERPROFILE%\kpi-store\kpi_store\kpi_store.example.toml` to `%USERPROFILE%\kpi-store-local\kpi_store.toml`.
2. Open `%USERPROFILE%\kpi-store-local\kpi_store.toml` in Notepad.
3. Set `warehouse_id` to the ID of your SQL warehouse. Change nothing else. The file already holds the sandbox's values:

   ```toml excerpt=kpi_store/kpi_store.example.toml
   [databricks]
   write_catalog = "idp_sbx"
   write_schema = "kpi_store"         # epm_triples and epm_store_markers live here
   tech_graph_schema = "tech_graph"
   volume = "releases"                # the volume <write_catalog>.<write_schema>.<volume>
   read_catalogs = ["idp_sbx", "synapse_dev"]
   warehouse_id = ""                  # used only outside the notebook (the sync check); may stay empty

   [names]                            # the ontology's catalog name = this environment's catalog name
   idp_sbx = "idp_sbx"
   synapse_dev = "synapse_dev"

   [skip]
   schemas = ["information_schema", "bronze_replica_*", "kpi_store_poc"]
   tables = ["*__ct", "attrep_*"]
   ```

   Leave the `sha256` line of zeros as it is. The runner writes the zip's real checksum into the copy it uploads.

4. Save the file and close Notepad.
5. In File Explorer, copy `%USERPROFILE%\kpi-store\kpi_store\stores.example.toml` to `%USERPROFILE%\kpi-store-local\stores.toml`.
6. Open `%USERPROFILE%\kpi-store-local\stores.toml` in Notepad and set these lines. Leave every other line as it is. The file's other paths, such as `runs` and `robot.jar`, have no drive: such a path starts at the folder of `stores.toml`, so they hold wherever your local folder is. A path that you write yourself may be a full one, with `/` in place of each backslash, and `~` at its start stands for your user folder.

   | Table | Line | Set it to |
   |---|---|---|
   | `[neo4j.local]` | `password` | The password you chose in Neo4j Desktop. |
   | `[neo4j.local]` | `plugins_folder` | The path of the `plugins` folder you noted, with `/` in place of each backslash. |
   | `[neo4j.enterprise]` | `uri` | The Enterprise server's address, such as `neo4j://` and the server's name and `:7687`. |
   | `[neo4j.enterprise]` | `username` | Your user name on the Enterprise server. |
   | `[neo4j.enterprise]` | `password` | Your password on the Enterprise server. |

   The `database` line of `[neo4j.enterprise]` already reads `businessprocessarchitecturegraph`. Name the database itself there, never an alias. The copy refuses an alias.

   The notebook is imported into `/Workspace/Shared/kpi_store`. If you may not write there, set `workspace_folder` to a folder of your own, such as `/Workspace/Users/` and your sign-in name and `/kpi_store`.

   Leave `environment_version = "2"` as it is. The notebook run then asks for serverless environment version 2, which has Python 3.11. It is the version that the rehearsal workspace gave the test runs, which named none (measured on 2026-11-14). A settings file without the line gets the same. `""` leaves the choice to the workspace, and the notebook also runs on the Python 3.10 of environment version 1.

7. Save the file and close Notepad.
8. Tell every command where the file is. Then close PowerShell and open it again, because the setting reaches new windows only.

   ```powershell run=windows-account os=windows status-only
   setx KPI_STORE_LOCAL "$HOME\kpi-store-local\stores.toml"
   ```

   Type it in PowerShell, which puts the path of your user folder into the value. Keep the quotes: a user name may hold a space.

   It answers `SUCCESS: Specified value was saved.` From then on no command of this guide needs the file's path.

### Sign in to Databricks

The sign-in is OAuth in your browser. No token is made or stored in a file of the release.

1. Run this command with your workspace's address in place of `<your workspace URL>`.

   ```powershell skip reason="needs-browser-sign-in: opens the sign-in page of the reader's workspace"
   databricks auth login --host <your workspace URL> --profile DEFAULT
   ```

2. Sign in on the page that opens in your browser. The terminal then says that the profile `DEFAULT` was saved.

When the sign-in expires later, a run fails at its first Databricks step. Run the same command again and repeat the run.

### Run the setup check

1. In PowerShell, go to the release folder. Every later command in this guide starts there.

   ```powershell run=windows-account os=windows status-only
   cd $HOME\kpi-store
   ```

2. Run the setup check. It only reads. It changes nothing on your machine or on any server.

   ```powershell run=first-run
   python -m kpi_store.setup_check
   ```

   ```text expect
   ok   python              Python <version>
   ok   packages            rdflib 7.6.0, pyshacl 0.40.2, owlrl 7.6.2, pyoxigraph 0.5.13, neo4j 6.4.1, databricks-sdk 0.164.0, sqlglot 30.31.0, pyyaml 6.0.3, openpyxl 3.1.5
   ok   local-settings      <your local settings file>, outside the release folder
   ok   kpi-store-settings  <your settings file with its schema and volume and SQL warehouse>
   ok   java                Java <version and where it is>
   ok   fuseki-jar          <the jar> has the pinned SHA-256
   ok   robot-jar           <the jar> has the pinned SHA-256
   ok   bash                <where bash is>
   ok   uv                  <where uv is>
   ok   check-script-tools  inside bash: <the Python it found> and uv <version>
   ok   databricks-cli      Databricks CLI <version and where it is>
   ok   databricks-auth     signed in through the profile <your profile>
   ok   neo4j-local         Neo4j 2025.06.2, n10s 2025.06.1, APOC 2025.06.2, database <your local database>
   ok   neo4j-plugins       <your plugins folder> holds both pinned plugin jars
   ok   neo4j-enterprise    database businessprocessarchitecturegraph is there and holds 0 node(s)
   15 of 15 checks passed
   ```

3. Read the last line. If it says `15 of 15 checks passed`, go to "The first run".
4. If a line starts with `FAIL`, do what its `fix:` line says, then run the setup check again. The table below adds what the fix line leaves out.
5. Read the line `neo4j-enterprise`. It must say `holds 0 node(s)` before your first run. If it holds nodes, stop and find out whose they are.

| Check | When it fails |
|---|---|
| `python` | Install Python 3.11 or later, or activate a virtual environment of one, so that `python` starts it. |
| `packages` | Run the install line that the check prints. It names the Python that ran the check, by its path, and the packages that differ. |
| `local-settings` | Open a new PowerShell window, so that `KPI_STORE_LOCAL` is set. The file must lie outside the release folder. |
| `kpi-store-settings` | Correct the line that the check names in `%USERPROFILE%\kpi-store-local\kpi_store.toml`. An empty `warehouse_id` fails this check. |
| `java` | Install Java 21 and open a new terminal. If Java is still not found, name `java.exe` in `[fuseki]` `java`. |
| `fuseki-jar`, `robot-jar` | Download the file again and save it under the name the check prints. |
| `bash` | Install Git for Windows, or name `bash.exe` in `[tools]` `bash`. |
| `uv` | Run `python -m pip install uv`. |
| `check-script-tools` | Inside Git Bash, no Python 3.11 or later was found, or `uv` was not found. Run `python -m pip install uv`. Python's folder and its `Scripts` folder must be on `PATH`, which the tick in the installer did. Open a new terminal. |
| `databricks-cli` | Install the Databricks command line and open a new terminal. If it is still not found, name `databricks.exe` in `[databricks]` `cli`. |
| `databricks-auth` | Sign in again ("Sign in to Databricks"). |
| `neo4j-local` | Start the instance in Neo4j Desktop. Check the password, and that the two jars and the line in `neo4j.conf` are there. Restart the instance. |
| `neo4j-plugins` | Copy the two jars into the `plugins` folder again and restart the instance. |
| `neo4j-enterprise` | Check the address, user name and password. If the database is missing, ask the server's administrator for it. |

## The first run

The first run changes nothing in the ontology and loads nothing. It checks the release, uploads it, and compares it with the sandbox.

1. See what the run will do. This prints each step's commands and runs nothing.

   ```powershell run=first-run
   python -m kpi_store.runner --dry-run
   ```

   ```text expect
   run <run ID> (dry run): cut, check, zip, volume, upload, notebook, report, fuseki, neo4j, enterprise, sync, summary
   cut: no report waits to be cut
   check: would run the check script
   ...
   summary: would print the run's summary
   ```

2. Start the first run. The step `check` prints nothing until it ends. It took about 10 minutes on the Mac of the test runs, 21 minutes on a Windows test machine with 4 cores, and about 40 minutes on the Windows laptop of the first real run. The other steps took about 3 minutes.

   ```powershell run=first-run exit=3
   python -m kpi_store.runner
   ```

   ```text expect
   run <run ID>: cut, check, zip, volume, upload, notebook, report, fuseki, neo4j, enterprise, sync, summary
   cut: no report waits to be cut
   check: all checks passed
   zip: kpi-store-1.2.zip: <count> files, SHA-256 <checksum>
   volume: <the volume and what the step created>
   upload: kpi-store-1.2.zip and kpi_store.toml are in <the path in the volume>
   notebook: notebook run <number> stopped on a report: 1 row(s) block
   the notebook stopped: 1 row(s) block the load, of <count> in the report
     <row> column-renamed <catalog>.gold_commercial_core.mips_mpr_executive_summary_fact: ChangeValue -> Change_Value_Amount; recommended: accept
   report: STOPPED. Next step: clear the report: edit the decision column of <the file to clear> (each holds the recommended decision), write your role or initials in decided_by on every row you decide, save, then run the same command again
   ```

3. Read the last line. `report: STOPPED` is the result you want here. The run ended with exit code 3, which means it waits for you.

On the sandbox, the row that blocks names the catalog `idp_sbx`.

If the run ends on another line, go to "When a step fails".

## The first report

The run left three files in `%USERPROFILE%\kpi-store-local\runs\pending`:

| File | What it is |
|---|---|
| `discovery-report.to-clear.csv` | The rows for you to clear. Each row's `decision` holds the recommended decision. |
| `discovery-report.json` | The report as the notebook wrote it. Do not edit it. |
| `discovery-report.csv` | The same rows with no decision filled in. Do not edit it. |

### The rows to expect on the sandbox

The table lists what the comparison found by hand on the sandbox on 2026-11-10. The row IDs in your report may differ. Read each row by its `kind`, `object`, `ontology_value` and `found_value`.

| Rows | `kind` | What the row says | Decide on the first run | What the cut does |
|---|---|---|---|---|
| 1 | `column-renamed`, the only row that blocks | On the gold table `mips_mpr_executive_summary_fact`, the column `ChangeValue` is now `Change_Value_Amount`. | Accept. Write your role in `decided_by`. | Applies it in the correction. It is a breaking change, so the cut asks you to type the new name. |
| 2 | `column-case` | On the same table, `assessment_amount` is spelled `Assessment_Amount` and `Previous_amount` is spelled `Previous_Amount`. | Accept both. Write your role in `decided_by`. | Applies both in the same correction. |
| 1 | `second-source` | The executive summary view also serves the measure crack spreads. | Accept. Write your role in `decided_by`. | Applies it in the same correction. |
| 8 | `measure-link` | A filter of the Genie space links the executive summary view to a measure: crack spread, gasoline basis, gasoline cash, distillate basis, distillate cash, crude, renewable and NGL. | Leave `decided_by` empty. The Genie space's creator confirms each filter first. | Nothing now. A link with its filter needs a minor version of `data-product`. |
| 1 | `question` | The benchmark prices view has no measure of its own. | Leave it. It waits for the owner or the Genie space's creator. | Nothing. It lists the row as "waits". |
| 8 | `migration-pair` | A silver or gold table is fed by the `synapse_dev` table of the same name, which it replaces. | Leave `decided_by` empty. | Nothing now. The pair needs a minor version of `technical-graph`. |
| Several | `object-extra` | Databricks holds an object that the ontology does not name: the views `mpr_mips_crack_spread_price_fact_metricsfromsilver_vw` and `mpr_mips_crack_spread_price_fact_vw`, and the unused silver and gold tables in the same schemas. | Leave `decided_by` empty. | Nothing. |

The report may also hold `stale-data` rows. Each says that a table had no write for 35 days. They need no decision.

The report also counts what passed. Open `discovery-report.json` in Notepad and find `"passes"` near the top. Expect these three numbers:

```json parse
{"object_names": 33, "table_edges": 40, "metric_view_sources": 3}
```

They mean that all 33 object names of the ontology exist, all 40 table edges are in the lineage, and all 3 metric views read the sources the ontology names.

A row without your role in `decided_by` stays undecided, whatever its `decision` column holds. The next run reports it again. So you lose nothing by leaving a row.

Three decisions exist. `accept` applies the row's proposed fix, when a correction can hold it. `reject` changes nothing and records a standing decision, and the comparison then leaves that finding out for good. `environment setting` changes nothing in the ontology and tells you what to write in `kpi_store.toml`. Use `reject` on an `object-extra` row only when you are sure that the ontology must never name the object.

### When your report differs from the table

Do not clear a row that you do not understand.

| What you see | What to do |
|---|---|
| More than one row blocks, or another row blocks. | Stop. Do not run the command again. Report the rows' `kind`, `object`, `ontology_value` and `found_value` to the person who gave you the release. |
| A row of a kind the table does not list, which does not block. | Leave its `decided_by` empty and go on. Report it afterwards. |
| No `measure-link`, `second-source` or `question` row. | Go on. The notebook could list no Genie space with your sign-in. Report it afterwards. |
| The three numbers under `"passes"` are lower, and no extra row blocks. | Go on only when a `no-lineage` row explains each missing table edge. Otherwise stop and report it. |
| A step of this guide does not work as written. | That is a bug in the guide or in the code. Report the step and what the screen showed. |

### Clear the report

**Do not delete a row, and do not change any column but `decision`, `decided_by` and `note`.** A file with a missing row stops the next run.

1. In File Explorer, open `%USERPROFILE%\kpi-store-local\runs\pending`.
2. Open `discovery-report.to-clear.csv` in Excel.
3. Find each row that the table above tells you to accept.
4. Check that the row's `decision` reads `accept`.
5. Type your role or your initials in the row's `decided_by`, such as `the ontology owner`. The record of the cut keeps this text, so it takes a role or initials only: letters, digits, spaces, dots, hyphens and apostrophes. It refuses an e-mail address and a number of four digits or more.
6. Leave `decided_by` empty on every other row.
7. Choose "File", "Save As", and the file type "CSV UTF-8 (Comma delimited)". Keep the file's name and folder.
8. Close Excel. The runner cannot read the file while Excel holds it open.

The document test cannot open Excel. It does steps 2 to 8 with the block below, which writes the role on the rows of the three kinds that the table accepts. An agent that follows this guide may run it too. If you cleared the file by hand, skip it.

```python run=first-run
import csv
import os
import tomllib
from pathlib import Path

settings = Path(os.environ["KPI_STORE_LOCAL"])
with settings.open("rb") as f:
    run_folder = Path(tomllib.load(f)["release"]["run_folder"])
if not run_folder.is_absolute():
    run_folder = settings.parent / run_folder
path = run_folder / "pending" / "discovery-report.to-clear.csv"
with path.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))
for row in rows:
    if row["kind"] in ("column-renamed", "column-case", "second-source") and row["decision"] == "accept":
        row["decided_by"] = "the ontology owner"
with path.open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
print("decided:", ", ".join(row["kind"] for row in rows if row["decided_by"]))
```

```text expect
decided: <the kind of each row that now has your role>
```

## The second run: the cut and the loads

The second run is the same command. It finds the cleared report and hands it to the cut tool. The cut tool shows its plan and asks you two things. After the cut, the run goes on by itself through every load.

**The cut changes the release folder.** It writes `data-product` `1.2.1-correction.1`, and a correction version of each module that requires it: `logical-model`, `technical-graph`, `value-stream` and `integration`. It also rebuilds the KPI intake pack in `kpi-intake`, so that the pack's pick lists name the new versions. It works in a temporary copy first. Your folder changes only after every step of the cut has passed.

1. Run the same command again. It takes about 40 minutes.

   ```powershell run=first-run types="Change_Value_Amount,yes"
   python -m kpi_store.runner
   ```

2. Read the plan that the cut tool prints. Check that "The cut applies" lists only the rows you accepted.
3. At the prompt `Type Change_Value_Amount to confirm:`, type `Change_Value_Amount` and press Enter. The prompt names the row and the change before it.
4. At the prompt `Type yes to cut these versions:`, type `yes` and press Enter.
5. Wait for the last line. Expect `every step passed`.

   ```text expect
   ...
   The cut applies (<count>):
   ...
   Versions the cut writes:
     data-product 1.2.0 -> 1.2.1-correction.1
     logical-model 1.0.0 -> 1.0.1-correction.1
     technical-graph 1.1.0 -> 1.1.1-correction.1
     value-stream 1.2.0 -> 1.2.1-correction.1
     integration 2.5.0 -> 2.5.1-correction.1
   ...
   cut: cut the cleared report: <count> row(s) decided, <count> left undecided
   check: all checks passed
   zip: kpi-store-1.2.zip: <count> files, SHA-256 <checksum>
   volume: <the volume> is there
   upload: kpi-store-1.2.zip and kpi_store.toml are in <the path in the volume>
   notebook: notebook run <number> loaded: <count> triples in <catalog>.<schema>.epm_triples, hash <hash>
   report: no row blocks; Databricks marker of <time>, <count> rows; technical graph loaded in Databricks, its file fetched
   fuseki: loaded, <count> graphs, <count> triples, RDFC-1.0 hash <hash> equal in the store and the release files (<which server and where it keeps the data>); technical graph loaded, <count> triples
   neo4j: loaded, <count> nodes, <count> relationships, 0 SHACL violations over <count> constraints, round trip lost 0 and added 0, graph hash <hash>; technical graph loaded, <count> nodes
   enterprise: copied, <count> nodes, <count> relationships, graph hash <hash> equal to the local graph's; technical graph loaded, <count> nodes
   ...
   sync: all <count> lines read current
   summary of run <run ID>:
   ...
   summary: the run's files are in <the folder of the run>
   every step passed
   ```

If you type anything else at a prompt, the cut changes nothing and the run stops at `cut: FAILED`. The report stays in `pending`. Run the same command again.

If the run stops after the cut, do not clear the report again. The cut is done. Go to "When a step fails" and go on from the step that failed.

### What each line tells you

| Line | What it proves |
|---|---|
| `cut` | The cut wrote the correction versions and the record `business_architecture\ontology\discovery-runs\` and the run's ID and `.md`. |
| `check` | The release folder, with the correction, passes every check of the release. |
| `zip`, `upload` | The zip of the corrected release and the settings with its checksum are in the volume. |
| `notebook`, with `loaded` | No row blocks any more. The notebook loaded `epm_triples`, read it back, and found the same RDFC-1.0 hash as the release files. Then it wrote the marker row. |
| `report` | The runner fetched the technical graph's file, which the notebook built from the workspace's real objects. |
| `fuseki` | Fuseki holds the release. Its hash equals the release files' hash. |
| `neo4j` | The local Neo4j holds the release, and every check passed there: 0 SHACL violations, and a round trip that lost 0 triples and added 0. |
| `enterprise` | `businessprocessarchitecturegraph` holds a copy whose graph hash equals the local graph's. |
| `sync` | Every store reads `current`. |

`loaded` in the `notebook` line is the word to look for. `current` and `marked` also mean that Databricks holds this release. `blocked` means that a row still blocks.

### Replace what Enterprise holds: one case

The copy stops when `businessprocessarchitecturegraph` already holds KPI Store nodes of another release. It then says how many, and changes nothing. This happens after any later change to the ontology, and after a copy that was cut off halfway.

**The replace deletes every node in that database that carries the KPI Store's marks, before it copies.** "The limits" lists the marks. It deletes no node without them. When the database holds such a node, the copy stops whatever you decided.

One case needs a person. The marks are those of the release you copy. When that release no longer holds a model, a class of the technical graph or a label that the earlier release had, the earlier release's nodes of that kind no longer carry the marks. The copy then stops and names them, also with the replace allowed. Ask the database's administrator to remove those nodes, then run the step again.

If the `enterprise` step stops for that reason, run the step again with the replace allowed:

```powershell run=first-run
python -m kpi_store.runner --from enterprise --replace-enterprise
```

```text expect
run <run ID>: enterprise, sync, summary
enterprise: <what the copy did>
...
sync: all <count> lines read current
...
the steps that ran passed; left out: cut, check, zip, volume, upload, notebook, report, fuseki, neo4j (not run, so not checked)
```

The `enterprise` line starts with `copied` after a replace. When the database already holds this release, it starts with `current` and nothing was replaced. The document test runs the command in that state, right after the second run.

Do not add `--replace-enterprise` to a first run. An empty database needs no replace, and without the option the copy cannot delete anything.

## The sync check

The sync check reads the four stores and writes nothing. The runner ran it as its `sync` step. Run it alone whenever you want to know whether a store is behind.

```powershell run=first-run
python -m kpi_store.sync_check
```

```text expect
databricks      current     <why>
jena            current     <why>
neo4j           current     <why>
enterprise      current     <why>
lm:neo4j        current     <why>
lm:enterprise   current     <why>
tech:databricks current     <why>
tech:jena       current     <why>
tech:neo4j      current     <why>
tech:enterprise current     <why>
```

Each line names a store, then its status, then the reason.

| Line | What it compares |
|---|---|
| `databricks` | The marker row and the rows per graph of `epm_triples` with the release folder. |
| `jena` | Each named graph's triple count in Fuseki with the release folder. |
| `neo4j`, `enterprise` | The database's marker, its counts and its graph hash with the release folder. |
| `lm:neo4j`, `lm:enterprise` | The logical models in that database with the release's logical-model package. |
| `tech:` and a store | The technical graph in that store with the file the runner last fetched. |

| Status | Meaning | What to do |
|---|---|---|
| `current` | The store holds this release. | Nothing. |
| `behind` | The store holds another release. | Run the runner again. |
| `changed` | The store's content changed after its load. | Run the runner again. Find out what wrote to the store. |
| `unmarked` | The store holds data and no marker. | Run the runner again. |
| `empty` | The store holds nothing. Fuseki reads `empty` when its data folder was deleted. | Run the runner again. |
| `unreachable` | The store did not answer, or a setting is missing. The reason says which. | Start the store, or correct the setting. |
| `not checked` | No technical graph file was fetched yet. | Run `python -m kpi_store.runner --from notebook`. |
| `left out` | The sync check was told with `--no-tech-graph` to leave the technical graph out. | Nothing. |

The command ends with exit code 0 only when every line reads `current` or `left out`.

## Run it again: nothing changes

A second run on the same release must change nothing. It proves that the loads are repeatable.

1. Run the same command a third time. It takes about 20 minutes.

   ```powershell run=first-run
   python -m kpi_store.runner
   ```

   ```text expect
   run <run ID>: cut, check, zip, volume, upload, notebook, report, fuseki, neo4j, enterprise, sync, summary
   cut: no report waits to be cut
   check: all checks passed
   zip: kpi-store-1.2.zip: <count> files, SHA-256 <checksum>
   volume: <the volume> is there
   upload: kpi-store-1.2.zip and kpi_store.toml are in <the path in the volume>
   notebook: notebook run <number> current: <count> triples in <catalog>.<schema>.epm_triples, hash <hash>
   report: no row blocks; Databricks marker of <time>, <count> rows; technical graph <its status> in Databricks, its file fetched
   fuseki: current, <count> graphs, <count> triples, RDFC-1.0 hash <hash> equal in the store and the release files (<which server and where it keeps the data>); technical graph <its status>, <count> triples
   neo4j: current, <count> nodes, <count> relationships, 0 SHACL violations over <count> constraints, round trip lost 0 and added 0, graph hash <hash>; technical graph <its status>, <count> nodes
   enterprise: current, <count> nodes, <count> relationships, graph hash <hash> equal to the local graph's; technical graph <its status>, <count> nodes
   ...
   sync: all <count> lines read current
   summary of run <run ID>:
   ...
   every step passed
   ```

2. Check that the lines `notebook`, `fuseki`, `neo4j` and `enterprise` each say `current` right after the step's name. `current` means the step found this release in the store and wrote nothing.

The end of each line names the technical graph, and that part may say `loaded`. The notebook builds the technical graph again from the workspace on every run. When the workspace's objects, lineage or jobs changed since the last run, the graph differs and each store loads it again. The runs of this guide are themselves jobs in the workspace, so this happened in the test.

The loads are done. Keep `%USERPROFILE%\kpi-store-local` and the release folder. The release folder now holds the correction, and every later change starts from it.

## What the runner does, step by step

The runner is `kpi_store/runner.py`. It runs twelve steps in order and stops at the first one that fails. Each step prints one line and writes its result to the run's folder, under `steps`. You can run the chain by hand, one step at a time, with `--only` and the step's name. A step run that way continues the newest run. Its last line names the steps it left out. Only a run of the whole chain says `every step passed`.

The commands below ran after the third run, so each finds its work done.

### `cut`

It calls the cut tool, `kpi_store/cut.py`, when a cleared report waits in `runs\pending`. The cut tool reads the report and your decisions, shows its plan, and asks you to approve. It then changes the tables of the `data-product` module, rebuilds the module, and writes the correction version of it and of each module that requires it. It works in a temporary copy and changes the release folder only when every step has passed.

It reads `runs\pending\discovery-report.json` and `discovery-report.to-clear.csv`. It writes new packages under `business_architecture\ontology\releases`, the record of the cut under `business_architecture\ontology\discovery-runs`, and the rebuilt KPI intake pack under `kpi-intake`. With no report waiting, it does nothing.

```powershell run=first-run
python -m kpi_store.runner --only cut
```

```text expect
run <run ID>: cut
cut: no report waits to be cut
the steps that ran passed; left out: <the other steps> (not run, so not checked)
```

### `check`

It runs `scripts/check.sh` with bash. The script rebuilds every package and compares it with the one on disk. It runs the competency questions and every test. It checks that the generated pages equal their sources and that every code block of the documents works. After a cut it reads the code blocks and runs none, because their examples show the release as shipped. `scripts/DOC-SNIPPETS.md` explains this under "The release the examples describe".

It reads the release folder. It writes only `check.log` in the run's folder. It took about 10 minutes on a Mac and 21 minutes on a Windows machine with 4 cores.

```powershell run=first-run
python -m kpi_store.runner --only check
```

```text expect
run <run ID>: check
check: all checks passed
the steps that ran passed; left out: <the other steps> (not run, so not checked)
```

### `zip`

It packs the release folder into one zip, in `runner.py` itself. The same files always give the same zip: the entries are sorted, each has one fixed date, and text files get the same line ends. It then copies your `kpi_store.toml` and writes the zip's SHA-256 into the copy.

It reads the release folder and `%USERPROFILE%\kpi-store-local\kpi_store.toml`. It writes the zip and the settings copy to the run's folder, under `upload`. It stops when a settings file in the release folder holds a password.

```powershell run=first-run
python -m kpi_store.runner --only zip
```

```text expect
run <run ID>: zip
zip: kpi-store-1.2.zip: <count> files, SHA-256 <checksum>
the steps that ran passed; left out: <the other steps> (not run, so not checked)
```

### `volume`

It asks Databricks, through the Databricks command line, whether the schema and the volume exist. It creates each one that is missing.

It reads `write_catalog`, `write_schema` and `volume` from `kpi_store.toml`. It writes nothing when both exist.

```powershell run=first-run
python -m kpi_store.runner --only volume
```

```text expect
run <run ID>: volume
volume: <the volume> is there
the steps that ran passed; left out: <the other steps> (not run, so not checked)
```

### `upload`

It copies the zip, then the settings copy, into the volume with the Databricks command line. The zip goes first, so the settings never name a zip that is not there.

It reads the two files of the `zip` step. It writes them to the volume and replaces the ones of the run before.

```powershell run=first-run
python -m kpi_store.runner --only upload
```

```text expect
run <run ID>: upload
upload: kpi-store-1.2.zip and kpi_store.toml are in <the path in the volume>
the steps that ran passed; left out: <the other steps> (not run, so not checked)
```

### `notebook`

It imports `kpi_store/notebook/kpi_store_load.py` into the workspace folder as the notebook `kpi_store_load`. It submits the notebook as a one-time job run on serverless compute, waits for it, and reads its result.

The notebook has six cells.

| Cell | What it does |
|---|---|
| 1 | Text. It says what the notebook does and lists its three parameters: `settings_path`, `mode` and `stale_after_days`. |
| 2 | Installs six Python packages at pinned versions for this run: `databricks-sdk`, `pyoxigraph`, `rdflib`, `sqlglot`, `pyyaml` and `tomli`. The last reads the settings file on Python 3.10, which has no reader of its own. |
| 3 | Restarts Python, so that the run uses the packages of cell 2. |
| 4 | Prints the version of Python that the compute runs, and stops on one below 3.10. |
| 5 | Defines the work. `bootstrap` reads `kpi_store.toml` from the volume, checks the zip's SHA-256 against it, unpacks the zip and validates the settings. `main` then runs the release's own code from the zip. |
| 6 | Runs `main` and ends the run with a summary in JSON, which the runner reads. |

`main` calls `kpi_store/load_databricks.py`. That code reads the workspace (`kpi_store/discovery.py`): the objects and columns, the metric view definitions, the lineage, the jobs that build the tables and the Genie spaces. It compares them with the ontology (`kpi_store/compare.py`) and writes the report. If a row blocks, it stops there. Otherwise it writes the release's triples to a staging table, reads them back, and compares their hash with the release files' hash. Only an equal staging table replaces `epm_triples`. Then it writes the comments on the table and its columns, and the marker row. Last, it builds the technical graph from what it read (`kpi_store/tech_graph.py`) and loads it the same way.

The notebook reads the catalogs that `kpi_store.toml` names and three system schemas. It writes to the two schemas of the limits, and to the volume: the report files and `tech-graph.nq`, in one `reports` folder per run.

```powershell run=first-run
python -m kpi_store.runner --only notebook
```

```text expect
run <run ID>: notebook
notebook: notebook run <number> current: <count> triples in <catalog>.<schema>.epm_triples, hash <hash>
the steps that ran passed; left out: <the other steps> (not run, so not checked)
```

### `report`

When the notebook stopped on a report, this step fetches the report from the volume into `runs\pending`. It prints the rows that block, writes the copy for you to clear, and stops the run. When the notebook loaded, it fetches `tech-graph.nq` into `runs\tech-graph` instead, and checks that the file is the one the notebook loaded.

```powershell run=first-run
python -m kpi_store.runner --only report
```

```text expect
run <run ID>: report
report: no row blocks; <the marker and the technical graph>
the steps that ran passed; left out: <the other steps> (not run, so not checked)
```

### `fuseki`

It calls `kpi_store/load_fuseki.py`. That code checks Java and the jar's checksum. It uses the Fuseki that answers at the address of your local settings, or starts one from the jar. It builds the dataset that a current store holds and compares its RDFC-1.0 hash with the store's. When the hashes are equal it writes nothing. Otherwise it drops the graphs of earlier versions, replaces every graph, reads all of it back and compares again. Then it loads the technical graph.

It reads the release folder and `runs\tech-graph\tech-graph.nq`. It writes to the Fuseki dataset, which is kept in `%USERPROFILE%\kpi-store-local\fuseki-db`.

```powershell run=first-run
python -m kpi_store.runner --only fuseki
```

```text expect
run <run ID>: fuseki
fuseki: current, <what Fuseki holds>
the steps that ran passed; left out: <the other steps> (not run, so not checked)
```

### `neo4j`

It calls `kpi_store/load_neo4j.py`, which runs the `ontology-to-lpg` skill's steps. It checks the projection's rules, validates the release with SHACL, and runs the reasoner with ROBOT. **It empties the local database.** Before that, it stops, and changes nothing, when the database is the Enterprise database, or holds nodes but no marker of an earlier KPI Store load. It sends the triples in the request, validates the graph with SHACL in the database, and proves each compiled constraint with a failing case. It exports the graph again and compares it with what it loaded. It loads twice and compares the two graph hashes. Last, it loads the logical models and the technical graph, and writes the marker.

It reads the release folder and `robot.jar`. It writes to the local database, and its working files and report to `%USERPROFILE%\kpi-store-local\lpg-out`. When the database already holds this release, it writes nothing.

```powershell run=first-run
python -m kpi_store.runner --only neo4j
```

```text expect
run <run ID>: neo4j
neo4j: current, <what the local Neo4j holds>
the steps that ran passed; left out: <the other steps> (not run, so not checked)
```

### `enterprise`

It calls `kpi_store/copy_enterprise.py`. That code checks that the local graph is the one the load verified. It reads the local graph and writes it to `businessprocessarchitecturegraph` with plain Cypher, because the Enterprise server has no plugin. It then compares the copy's graph hash with the local graph's, checks the counts and each release tag, and writes the marker last.

It reads the local database and the load's report. It writes only to the one Enterprise database. When that database already holds this release, it writes nothing. It tells its own nodes from others by the marks that "The limits" lists, not by who wrote a node. So the database must be one that no other writer fills with ontology nodes of this release's shape.

```powershell run=first-run
python -m kpi_store.runner --only enterprise
```

```text expect
run <run ID>: enterprise
enterprise: current, <what Enterprise holds>
the steps that ran passed; left out: <the other steps> (not run, so not checked)
```

### `sync`

It calls `kpi_store/sync_check.py`, which "The sync check" above describes. It reads the four stores and writes nothing to them.

```powershell run=first-run
python -m kpi_store.runner --only sync
```

```text expect
run <run ID>: sync
...
sync: all <count> lines read current
the steps that ran passed; left out: <the other steps> (not run, so not checked)
```

### `summary`

It prints each step's result in this run, and writes `summary.json` in the run's folder.

```powershell run=first-run
python -m kpi_store.runner --only summary
```

```text expect
run <run ID>: summary
summary of run <run ID>:
...
summary: the run's files are in <the folder of the run>
the steps that ran passed; left out: <the other steps> (not run, so not checked)
```

## When a step fails

Each run ends with one of four exit codes. The last line of the run says which case you are in.

| Exit code | Last line | Meaning | What to do |
|---|---|---|---|
| 0 | `every step passed`, or `the steps that ran passed` and the steps left out | Every step that ran passed. | Nothing. |
| 1 | The step's name and `FAILED`, with the reason | A step failed. No later step ran. | Fix what the line names, then go on from that step. |
| 2 | `runner:` and the reason | A settings file is wrong or missing. Nothing ran. | Correct the file the line names. Run the setup check. |
| 3 | The step's name and `STOPPED. Next step:` | The run waits for you. | Do what the line says, then run the same command again. |

To go on from the step that failed, name it after `--from`. The run then continues the newest run and repeats nothing before that step. Its last line names the steps before it as left out. For example, when the Fuseki load failed:

```powershell run=first-run
python -m kpi_store.runner --from fuseki
```

```text expect
run <run ID>: fuseki, neo4j, enterprise, sync, summary
fuseki: current, <what Fuseki holds>
neo4j: current, <what the local Neo4j holds>
enterprise: current, <what Enterprise holds>
...
sync: all <count> lines read current
summary of run <run ID>:
...
the steps that ran passed; left out: <the other steps> (not run, so not checked)
```

The steps, in order, are `cut`, `check`, `zip`, `volume`, `upload`, `notebook`, `report`, `fuseki`, `neo4j`, `enterprise`, `sync` and `summary`. Each step's result is a file in `%USERPROFILE%\kpi-store-local\runs`, in the run's folder, under `steps`.

| Step that failed | Likely cause | What to do |
|---|---|---|
| `cut` | You typed another answer, or a row's `decided_by` is not a role. | Correct the file if the line says so. Run the same command again. |
| `check` | A check of the release failed. The line names `check.log` in the run's folder. | Read the end of `check.log`. See "What ran where" for the one case in which you may leave the step out. |
| `zip` | A file in the release folder sets a password. | Move that file out of the release folder. Run `python -m kpi_store.runner --from zip`. |
| `volume`, `upload` | The sign-in expired, or you may not create the schema. | Sign in again. If the line prints two SQL statements, run them in a Databricks SQL editor. Then run `python -m kpi_store.runner --from volume`. |
| `notebook` | The notebook run failed, or it still runs after 60 minutes. | Read the reason in the line. Run `python -m kpi_store.runner --from notebook`. A run that still runs is waited for again, not started twice. |
| `notebook`, with `Cannot launch the cluster` and `Invalid platform channel` | The workspace does not offer the serverless environment version that `[databricks]` `environment_version` names. The rehearsal workspace answered this way for version 1. | Set `environment_version` to a version the workspace offers, or to `""` for the workspace's own choice. Then run `python -m kpi_store.runner --from notebook`. |
| `fuseki` | Java or the jar is missing, or the port is in use. | Run the setup check. Then run `python -m kpi_store.runner --from fuseki`. |
| `neo4j` | The local instance is stopped, or a plugin is missing. | Start the instance. Run the setup check. Then run `python -m kpi_store.runner --from neo4j`. |
| `neo4j`, with `no marker of an earlier KPI Store load` or `names the Enterprise database` | `[neo4j.local]` names the Enterprise database, or a database that holds nodes but no KPI Store marker: other work, or a KPI Store load that stopped part-way. The load stopped before it changed anything. | If `[neo4j.local]` names the Enterprise database, or a database that holds other work, make a new, empty instance for the KPI Store, as "Set up the local Neo4j" says, and name it in `[neo4j.local]`. If it holds only a KPI Store load that stopped part-way, empty it in Neo4j Desktop. Then run `python -m kpi_store.runner --from neo4j`. |
| `enterprise` | The server did not answer, or the database holds nodes. | Read the line. For KPI Store nodes of another release, see "Replace what Enterprise holds". For any other node, stop and ask whose it is. |
| `sync` | A store is not current. The lines above name it. | Run the runner from the step that loads that store. |

A store load never runs after a notebook run that did not load. The run then stops with exit code 3 and says why.

To run one store's load by itself, use `--only` and the step's name, as "What the runner does, step by step" shows. The runner hands each load the technical graph's file. A load module started alone, such as `python -m kpi_store.load_fuseki`, does not know that file. The Fuseki load then stops, because it finds the technical graph's named graph and cannot tell whose it is.

## Record the load's report in the release folder

The release folder holds a summary of the last Neo4j load, `business_architecture\ontology\projection\projection-report.json`. After a cut it describes the release before the cut. The check script then prints a note that the report describes an earlier build. The note does not fail the check. These steps replace the summary with the one of your load and, in a Git copy, commit it.

In a Git copy, commit your own changes before the load, so that the commit of step 4 holds the record only.

1. Go to the projection's folder.
2. Take the load's result into the release folder. Write the folder that `[projection]` `out` names in your local settings in place of `<your Neo4j load folder>`.

   ```powershell run=first-run
   cd business_architecture/ontology/projection
   python pipeline.py record --run "<your Neo4j load folder>"
   cd ../../..
   ```

   ```text expect
   ...
   recorded: <count> nodes, <count> relationships, <count> triples and 2 inferred
   ```


3. Run the sync check again. Every line must still read `current`, because the record changes no package.

   ```powershell run=first-run status-only
   python -m kpi_store.sync_check
   ```

4. If the release folder is in Git, as "Keep the release folder in Git" says, commit what the record changed. The apply command and the cut refuse a Git copy with changes that are not committed. In a plain folder, leave this step out. First list the changes of the three files that the record writes:

   ```powershell excerpt=business_architecture/ontology/projection/test_pipeline.py
   cd business_architecture/ontology/projection
   git status --short inferred.nt projection-manifest.json projection-report.json
   ```

   If it lists no file, the record wrote each file as it was. Go back to the release folder with `cd ../../..`, and leave the commit out. Otherwise commit the files it lists. The command commits these three files only, and leaves any other change as it was.

   ```powershell excerpt=business_architecture/ontology/projection/test_pipeline.py
   git commit -m "Record the Neo4j load" inferred.nt projection-manifest.json projection-report.json
   cd ../../..
   ```

The command refuses a load that read other files than this release folder's, and a load whose report did not pass.

## Empty every store and load again

Use this section to show the load again from nothing, for example in a demonstration. One command empties the four stores. The release folder, the settings and every report stay, so the next step is the normal load.

**The command deletes the KPI Store's data in all four stores.** It first prints what it will delete in each store. It deletes only after you type `reset`.

| Store | What the command deletes | What it keeps |
|---|---|---|
| Neo4j Enterprise | In `businessprocessarchitecturegraph`: every node that carries the KPI Store's marks, with its relationships. "The limits" lists the marks. | Every node without the marks, and the constraint `n10s_unique_uri`. |
| The local Neo4j | The nodes that the load wrote, with their relationships. Then the constraint `n10s_unique_uri`, which is the only constraint that the load makes. | A node that the load did not write, and every other constraint. The output lists both. |
| Fuseki | It stops the Fuseki that the load started. Then it deletes the folder `%USERPROFILE%\kpi-store-local\fuseki-db`. | A Fuseki that you started yourself. The command does not stop it, and it then leaves the folder. |
| Databricks | The tables `epm_triples` and `epm_store_markers` in `idp_sbx.kpi_store`. The tables `tech_graph_triples` and `tech_graph_markers` in `idp_sbx.tech_graph`. | The two schemas, the volume `releases` with the zip and every report, and the notebook. |

The command never changes the release folder, `%USERPROFILE%\kpi-store-local\runs` or `%USERPROFILE%\kpi-store-local\lpg-out`.

The reset is `kpi_store/reset.py`. It has no deletion rule of its own. In both Neo4j databases it deletes by the marks that the copy uses, and on Enterprise it passes the copy's guard. In Databricks every statement passes `Gate`, as in "The limits".

The reset leaves a store alone in four cases. It then empties the other stores and ends with exit code 1.

| Case | Why the reset leaves the store alone |
|---|---|
| The store does not answer, or a setting for it is missing. | The reset cannot read what the store holds. |
| A relationship in a Neo4j database joins a KPI Store node to a node without the marks. | The delete removes a node with its relationships, so it would remove a relationship that another writer made. The reset counts such relationships before it asks. It counts them again at the start of each transaction that deletes a batch of 1,000 nodes. When it finds one, it deletes no further node in that database. The line gives their number and the labels at the far end. This holds for Enterprise and for the local Neo4j. |
| Any part of the path in `[fuseki]` `data_folder` is a link, or the folder holds a file that is no part of a Fuseki dataset. | The settings must name the folder that is deleted. The reset resolves the path once, checks that folder immediately before the delete, and deletes that same folder. |
| `kpi_store.toml` names no `warehouse_id`. | The reset runs SQL from your machine only through a SQL warehouse. It prints the four `DROP TABLE` statements for you to run. |

**Run the reset when nothing else writes to these stores.** The reset checks immediately before it deletes, and it locks nothing. A relationship that another writer attaches in the instant between a batch's check and its delete is not caught, and the delete removes it with its node. A part of the Fuseki folder's path that is changed to a link in the instant between the check and the delete is not caught either.

The exit code is 0 only when every store that the command names holds nothing of the KPI Store at the end. This holds for a store that you named and for a store that the default chose. To leave a store out on purpose, use `--skip` and its name.

1. See what the command will delete. This reads the four stores and deletes nothing.

   ```powershell run=first-run
   python -m kpi_store.runner --reset --dry-run
   ```

   ```text expect
   reset (dry run): what would be deleted in enterprise, neo4j, fuseki and databricks. Nothing is deleted yet
   enterprise: in the database businessprocessarchitecturegraph, delete <count> node(s) that carry the KPI Store's marks, with their relationships (<the count for each label>)
     the uniqueness constraint that the copy made stays; the next copy uses it
   neo4j: in the local database <your local database>, delete <count> node(s) that the load wrote, with their relationships (<the count for each label>), then drop the constraint that the load made (n10s_unique_uri)
   fuseki: stop the Fuseki that the load started, then delete the dataset folder <your Fuseki data folder> (<count> graph(s), <count> triples)
   databricks: drop 4 table(s): <the four tables with the rows of each>
   kept: the release folder, the run folder with every run's files and reports, and in Databricks the two schemas, the volume with the zip and the reports, and the notebook
   dry run: nothing was deleted
   ```

2. Check each line. A line that says `cannot be emptied` or `cannot be read` names a store that the reset will leave alone, and the reason. The last line then says that the reset would end with exit code 1.
3. Run the reset. **This step deletes.** It prints the same lines again and then asks.

   ```powershell run=first-run types="reset"
   python -m kpi_store.runner --reset
   ```

4. At the prompt `Type reset to delete this, or press Enter to stop:`, type `reset` and press Enter. Any other answer deletes nothing.
5. Read the last line. Expect this:

   ```text expect
   ...
   reset done: enterprise, neo4j, fuseki and databricks hold nothing of the KPI Store. To load again, run: python -m kpi_store.runner
   ```

6. Run the sync check. It reads `unmarked` for Databricks and for the two Neo4j databases. It reads `unreachable` for `jena`, because Fuseki is stopped. The command ends with exit code 1, because no store holds the release now.

   ```powershell run=first-run exit=1
   python -m kpi_store.sync_check
   ```

   ```text expect
   databricks      unmarked    <why>
   jena            unreachable <why>
   neo4j           unmarked    <why>
   enterprise      unmarked    <why>
   lm:neo4j        unmarked    <why>
   lm:enterprise   unmarked    <why>
   tech:databricks unmarked    <why>
   tech:jena       unreachable <why>
   tech:neo4j      unmarked    <why>
   tech:enterprise unmarked    <why>
   ```

7. Load the stores again with the normal run, as in "Run it again: nothing changes". Do not add `--replace-enterprise`, because the database holds no KPI Store node. The load starts Fuseki again. This time the lines `notebook`, `fuseki` and `neo4j` say `loaded`, and the line `enterprise` says `copied`. In the test run, the steps after `check` took 9 minutes.

   ```powershell run=first-run
   python -m kpi_store.runner
   ```

   ```text expect
   run <run ID>: cut, check, zip, volume, upload, notebook, report, fuseki, neo4j, enterprise, sync, summary
   cut: no report waits to be cut
   check: all checks passed
   ...
   notebook: notebook run <number> loaded: <count> triples in <catalog>.<schema>.epm_triples, hash <hash>
   ...
   fuseki: loaded, <count> graphs, <count> triples, RDFC-1.0 hash <hash> equal in the store and the release files (<which server and where it keeps the data>); technical graph loaded, <count> triples
   neo4j: loaded, <count> nodes, <count> relationships, 0 SHACL violations over <count> constraints, round trip lost 0 and added 0, graph hash <hash>; technical graph loaded, <count> nodes
   enterprise: copied, <count> nodes, <count> relationships, graph hash <hash> equal to the local graph's; technical graph loaded, <count> nodes
   ...
   sync: all <count> lines read current
   ...
   every step passed
   ```

Three options change what the reset does.

| Option | What it does |
|---|---|
| `--only fuseki,neo4j` | Empties only the stores you name. The names are `enterprise`, `neo4j`, `fuseki` and `databricks`. |
| `--skip databricks` | Empties every store but the ones you name. |
| `--yes` | Does not ask before it deletes. Use it only in a script. |

The reset empties the stores one after another, and it cannot undo a deletion.

| What you see | What it means | What to do |
|---|---|---|
| A store's line says `cannot be emptied` or `cannot be read`, and the last line starts with `reset: NOT DONE` | The reset left that store alone. It emptied the others and ended with exit code 1. | Do what the line says, then run the same command again. To leave the store out on purpose, add `--skip` and its name. |
| A store's line says `FAILED`, then `reset: STOPPED at` and the store's name | The reset stopped there with exit code 1. That store may be partly emptied. The last line names the stores it did not reach. | Run the same command again. A store that is already empty has nothing to delete. |
| A store's line says `STOPPED by Ctrl+C` | You pressed Ctrl+C while that store was being emptied. It may be partly emptied. The last line names the stores that the reset did not reach. The exit code is 1. | Run the same command again. |
| The `databricks` line prints four `DROP TABLE` statements | `kpi_store.toml` names no `warehouse_id`, so the reset cannot run SQL from your machine. The exit code is 1. | Set `warehouse_id` and run the reset again. Or run the four statements in a Databricks SQL editor, and add `--skip databricks` to the reset. |
| A Neo4j line says that relationships join a KPI Store node to a node without its marks | Another writer attached its own nodes to KPI Store nodes. The line says whether the reset deleted nothing in that database, or how many nodes it had deleted before it found them. | Ask the owner of those nodes to remove the relationships, then run the same command again. |
| The `enterprise` line says that nodes without the marks stay | Another writer's nodes are in the database, with no relationship to a KPI Store node. The reset does not delete them, and the next copy stops while they are there. | Ask the owner of those nodes. |
| The `neo4j` line says that constraints that the load did not make stay | Someone made another constraint in the local database. The reset leaves it. The next load drops it, because the load empties this database. The load's check of the database looks at nodes and the marker only, so a constraint does not stop it. | Nothing, unless the constraint is yours to keep. Then move that work to another database. |

## How to undo

Each store is a copy of the release folder. You can empty a store and load it again at any time. This section returns each store to its state before your first run, by hand, and removes what the reset keeps: the release folder's correction, the volume, the schemas, the notebook, the Enterprise constraint and the runs' files.

To empty the stores and keep the rest, use `python -m kpi_store.runner --reset` instead, as "Empty every store and load again" shows.

### The release folder

The cut is the only step that changed the release folder.

1. Rename `%USERPROFILE%\kpi-store`, for example to `kpi-store-with-correction`.
2. Unpack `kpi-store-1.2.zip` again, as in "Unpack the release", and run the Git commands of "Keep the release folder in Git" there.

The stores then read `behind` until you load them again from that folder.

### Databricks

Before the first run, the two schemas held no KPI Store table.

**These statements delete the KPI Store's four tables.** They touch no other table.

1. Open a SQL editor in the Databricks workspace.
2. Run these statements.

   ```sql run=scratch-schemas status-only
   DROP TABLE IF EXISTS idp_sbx.kpi_store.epm_triples;
   DROP TABLE IF EXISTS idp_sbx.kpi_store.epm_store_markers;
   DROP TABLE IF EXISTS idp_sbx.tech_graph.tech_graph_triples;
   DROP TABLE IF EXISTS idp_sbx.tech_graph.tech_graph_markers;
   ```

3. To remove the uploaded zip, the settings copy and the reports too, drop the volume. **This deletes every report the runs wrote.**

   ```sql run=scratch-schemas status-only
   DROP VOLUME IF EXISTS idp_sbx.kpi_store.releases;
   ```

4. To remove the two schemas, drop them without `CASCADE`. Databricks then refuses a schema that still holds anything, so nothing of anyone else's can be lost.

   ```sql run=scratch-schemas status-only
   DROP SCHEMA IF EXISTS idp_sbx.kpi_store;
   DROP SCHEMA IF EXISTS idp_sbx.tech_graph;
   ```

5. In the workspace browser, delete the notebook `kpi_store_load` from the folder that your local settings name.

The document test runs the statements of steps 2 to 4 on two throwaway schemas of the rehearsal workspace. They hold the four tables and the volume, as the two schemas do after a run. The statements of step 4 pass only because steps 2 and 3 left both schemas empty.

### Fuseki

1. Stop the Fuseki that the load started. The command stops only that process.

   ```powershell run=first-run
   python -m kpi_store.load_fuseki --stop
   ```

   ```text expect
   fuseki: stopped process <number>
   ```

2. In File Explorer, delete the folder `%USERPROFILE%\kpi-store-local\fuseki-db`. The dataset is gone with it.

### The local Neo4j

The load emptied the local database before it loaded. What that database held before cannot come back. This is why the setup asks for a new instance.

1. To remove the KPI Store's copy, delete the instance in Neo4j Desktop.

### Neo4j Enterprise

Before the first run, `businessprocessarchitecturegraph` held no node. The setup check's `neo4j-enterprise` line showed that.

**The first statement deletes every node in the database you are connected to.** Run it only in `businessprocessarchitecturegraph`, and only if that database held 0 nodes before your first run.

1. Open Neo4j Browser or the Query tool on the Enterprise server.
2. Choose the database `businessprocessarchitecturegraph`.
3. Check which database you are in. The answer must be `businessprocessarchitecturegraph`.

   ```cypher run=enterprise-database
   CALL db.info() YIELD name RETURN name
   ```

   ```text expect
   name
   businessprocessarchitecturegraph
   ```

4. Delete the nodes, then the one constraint the copy made.

   ```cypher run=scratch-database status-only
   MATCH (n) CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 10000 ROWS;
   DROP CONSTRAINT n10s_unique_uri IF EXISTS;
   ```

5. Check that nothing is left. Both answers must be 0.

   ```cypher run=scratch-database
   MATCH (n) RETURN count(n) AS nodes_left;
   SHOW CONSTRAINTS YIELD name RETURN count(name) AS constraints_left;
   ```

   ```text expect
   nodes_left
   0
   constraints_left
   0
   ```

The document test runs step 3 on the test server's `businessprocessarchitecturegraph`, read only. It runs steps 4 and 5 on a database of its own with 25 made-up nodes and the same constraint, so that the database the other steps read stays loaded.

### The runs' files

1. Delete the folder `%USERPROFILE%\kpi-store-local\runs` to remove every run's files and reports from your machine.

## Where you can run it from

### A laptop

This is the design of this release. One person runs the runner on a Windows machine that reaches Databricks, the local stores and the Enterprise server.

| Machine | State |
|---|---|
| Windows 10 or 11 | The design. The test job runs this guide's chain on Windows: the setup check, the first run, the cleared report, the second run with the cut, the sync check, the reset and the load after it. It uses a rehearsal Databricks workspace. "What ran where" lists what that leaves open. |
| macOS | Every run of this guide's chain so far happened here. Write `python3` where this guide writes `python`, when that is your Python's name. Git Bash and `setx` are not needed. |

### A pipeline

This is not part of this release's tested path. The paragraphs below say what the code does today.

A run that finds no report to cut asks nothing. The document test runs the third run of this guide with no keyboard attached, and it passes. So a scheduler can start the same command, `python -m kpi_store.runner`, and read its exit code.

Two things need a person today.

| What | Why a pipeline cannot do it |
|---|---|
| Clearing the report | It is a judgement. A run that finds a blocking row ends with exit code 3 and waits. |
| The cut's two answers | The cut tool reads them from the keyboard. With no keyboard it changes nothing and the run ends with exit code 1. |

The sign-in is the third limit. Today it is `databricks auth login`, which opens a browser, and its session expires. A pipeline has no browser. This release makes and stores no token, so it has no other way in.

A service principal changes that. Databricks' page "Authorize service principal access with OAuth M2M" (last updated 2026-10-30, `https://docs.databricks.com/aws/en/dev-tools/auth/oauth-m2m`) describes the sign-in: OAuth for machines, with a client ID and a client secret. The runner passes `--profile` and the profile's name to every Databricks command. The sync check opens the Databricks SDK with the same profile. So the pipeline needs a profile in the file `.databrickscfg` in its home folder, with the three fields that the page names:

```ini parse
[kpi-store-pipeline]
host          = <your workspace URL>
client_id     = <the service principal's client ID>
client_secret = <the service principal's secret>
```

The pipeline writes that file from its secret store when a job starts, and deletes it when the job ends. `[databricks]` `profile` in the local settings then names `kpi-store-pipeline`. No run of this release has used such a profile.

### Inside Databricks

Part of the chain already runs there. The `notebook` step is a serverless job run in the workspace. It covers the comparison, the report, the load of `epm_triples` and the technical graph's tables.

| Part | Inside Databricks today |
|---|---|
| The comparison, the report and the Databricks load | Yes. The notebook does them. |
| A schedule | Not built. A Databricks job could run the notebook `kpi_store_load` on a schedule with the parameter `mode` set to `check`, which writes the report and loads nothing. This release ships no job definition. |
| The zip and the settings in the volume | No. The runner uploads them from your machine. |
| The cut | No. It changes the release folder and asks a person. |
| The Fuseki load and the two Neo4j loads | No. They need a network path from Databricks to those servers, and this release assumes none. |

## What changes later

Nothing in this section is part of this release's tested path.

### With a Databricks service principal

| Topic | Today | With a service principal |
|---|---|---|
| Who runs the job | You. The notebook runs with your rights. | The service principal. It needs the rights the run uses: to create the two schemas and the volume in the write catalog, to read the read catalogs and the three system schemas, to read the Genie spaces, and to write the workspace folder. |
| The sign-in | `databricks auth login` in a browser. | A profile with a client ID and a secret, as "A pipeline" shows. Nobody signs in. |
| The schedule | You start each run. | A scheduler starts the runner, or a Databricks job runs the notebook in `check` mode. |
| What stays manual | Clearing the report and the cut's two answers. | The same. |

### With n10s and APOC on Neo4j Enterprise

Today the load runs on a local Neo4j that has the two plugins, and a copy in plain Cypher takes the checked graph to Enterprise. That is what the code supports.

With the plugins on Enterprise, the load and the SHACL checks could run there directly. That is not built. Pointing `[neo4j.local]` at the Enterprise database is not the way: the load empties the database it is pointed at, every node of it, and the limit of this release is that it deletes KPI Store nodes only. The load refuses such settings and changes nothing. A direct load needs new code that removes only the KPI Store's nodes before it loads, as the copy does today. Until then, keep the local Neo4j and the copy.

## What ran where

Three places ran parts of this guide. No place ran all of it, and nothing ran on the client's sandbox or the client's Enterprise server.

| Place | What ran there |
|---|---|
| macOS, with a rehearsal Databricks workspace in the sandbox's shapes, a local Fuseki 6.2.0 and a local Neo4j 2025.06.2 Enterprise with n10s 2025.06.1 and APOC 2025.06.2 | The whole chain of this guide, through the runner: every command that the document test runs. That includes the reset of all four stores and the load after it. |
| The Windows test job (Windows Server 2025, Python 3.12, Java 21), with a rehearsal Databricks workspace | The whole check script. Then two parts. The first part runs the setup check with all 15 checks, the first run with `--skip check`, which stops on the report, the cleared report, the second run with the cut, the whole check and every load, and the sync check of the four stores. The second part runs the Fuseki load as its own command, twice, and the same chain with `--skip check` in both runs, so without the whole check. Then it runs the reset of the four stores with the typed word, a sync check that reads no store as current, the load again, `--replace-enterprise` on a copy that the job made incomplete, and the reset with `--yes`. Through the document test it runs the `setx` command and the `cd` of this guide, and the Cypher of "How to undo". |
| The client's sandbox and Enterprise server | Nothing yet. Your first run is the first. |

The notebook runs on the Python of the Databricks compute, not on yours. Its code and its tests ran on Python 3.10 and on Python 3.12: `scripts/check-notebook-side.sh` runs the notebook's tests on Python 3.10, in the test job on Linux and on Windows, and `scripts/check.sh` runs them on the machine's own Python. Those tests run the notebook's `main` against a made-up workspace, not on Databricks compute. On real compute the notebook ran only on the rehearsal workspace, on serverless environment version 2 with Python 3.11.10. A trial there on 2026-11-14 ran a one-cell notebook as a one-time run with a job-level environment: version 2 reported Python 3.11.10 and version 4 reported Python 3.12.3, so the run's own environment decides the Python of a notebook task. Databricks' page "Configure the serverless environment" (dated 2026-10-22) describes that override. The same workspace refused version 1, so Python 3.10 on Databricks compute itself is not proven by a test. The commands on your machine need Python 3.11 or later, which the setup check enforces.

These points are not proven on Windows, or not on the client's own objects. Each is written from the code and from the vendor's documentation.

| What | Why it is not proven | If it fails |
|---|---|---|
| Neo4j Desktop in place of a Neo4j server | The Windows job starts a Neo4j Enterprise server from its zip, with no Neo4j Desktop. | The setup check proves the instance, whatever started it. |
| The sign-in in a browser, and the client's sandbox | The Windows job signs in to a rehearsal workspace with a token, which is a secret in the settings of the repository on GitHub. The release holds no token. No test opens a browser, and no test reaches the sandbox. | Sign in again ("Sign in to Databricks"), and report the line. |
| Every step of "Install the programs" and "Unpack the release" | No test runs an installer. Of "Install the programs without administrator rights", the Windows job does the Java steps and the Databricks command line steps, with Python's `zipfile` in place of File Explorer. | Report the step. |
| The steps of "Set up the local Neo4j" | The Windows job used a Neo4j server, not Neo4j Desktop. The steps follow Neo4j Desktop's documentation ("Instance management"), and menu names may differ in your version. | Reach the same goal by the menu your version has. The setup check proves the result. |
| A new terminal after `setx KPI_STORE_LOCAL` | The Windows job runs the command and reads the value back from the account's settings. It opens no new terminal to read it there. | Add `--stores "$HOME\kpi-store-local\stores.toml"` to every command of this guide instead. |
| Clearing the report in Excel | The test edits the file with Python. The runner reads the CSV as UTF-8, with or without a byte-order mark, and reads only the columns `id`, `decision`, `decided_by` and `note`. | Edit the same three cells in Notepad instead. They are the last three values of each line. |
| The SQL and the Cypher of "How to undo", on the objects they name | The document test runs the SQL on two throwaway schemas of the rehearsal workspace, and the delete on a throwaway database of the test server. No run used them on the sandbox or on `businessprocessarchitecturegraph`. | Do not improvise. Report it. |
| `--replace-enterprise` on a database that holds an earlier release | The document test runs the command on a database that already holds this release, so nothing is replaced. The Windows job runs it on a copy that the job made incomplete by deleting 100 nodes. The copy stops there, and it passes with the replace allowed. A hand run on macOS did the same against the test server. | Report the line. |
| The two Git commands of step 4 of "Record the load's report in the release folder" | The document test runs this guide's chain in a plain folder, with no Git, so it does not run them. `business_architecture/ontology/projection/test_pipeline.py` runs them in a Git copy after a stand-in record, as part of the check script, which the test job runs on Linux and on Windows, and the document test checks that the guide's two blocks are the lines that test runs. | Run step 4's first block again. Commit the files it lists with step 4's second block, which commits those three files only. Ask about any other change that `git status` lists. |
| The rows of "The rows to expect on the sandbox" | They come from a comparison by hand. The rehearsal workspace gave the one blocking row and the two case-only rows. It has no Genie space, so no test produced the Genie rows. | Follow "When your report differs from the table". |

The check script passes on Windows in the test job. Your machine is another machine, with its own antivirus and its own folders, so one fallback stays. If the step `check` fails, read the end of `check.log`. If the failing test is about the release's content, stop and report it. If it is about the machine, such as a file that another program holds open, report it and leave the step out of the run:

```powershell run=first-run
python -m kpi_store.runner --skip check
```

```text expect
run <run ID>: cut, zip, volume, upload, notebook, report, fuseki, neo4j, enterprise, sync, summary
...
the steps that ran passed; left out: check (not run, so not checked)
```

A run with a step left out never says `every step passed`. Its last line names the step that was left out. On the first run the release folder is the one that was checked before it was zipped. After the cut, the cut tool has already verified each package it wrote against a fresh build and has run the competency questions.
