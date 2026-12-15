# Cortex

Cortex is a portable brain format for AI agents — a folder any model can load code that carries skills, memory, safety rules, and a growth loop where only a human approves changes.

Every agent session today starts from zero, and switching providers means re-explaining everything. Cortex makes the brain the artifact, not the conversation.

Build packs a source folder into a sealed or portable brain with SHA-256 checksums and redacted secrets. Birth is the first-load ritual: the receiving agent verifies every file listed in the manifest, confirms STOP.json is the first entry in the manifest read list, and states that nothing starts itself. Growth lets the agent propose memory changes as notes with a From line. A human accepts or rejects each note, so the brain compounds without anyone hand-editing the memory files.

`cortex_pack.py` builds a portable unsealed pack you can hand to anyone. Place will not install that pack. `scanner/pack_brain.py` builds a sealed pack that passes the Place installer. Place refuses a tampered file, a destination that already has files, and a folder that looks like a live agent home. A sibling is exempt when it is itself a Cortex brain: `manifest.json` format `cortex-pack-2`, a `BIRTH.md`, and no secret-shaped name. Finished brains can sit beside each other.

```bat
python cortex_pack.py <skills-folder>
python scanner/pack_brain.py --home <home> --out <pack>
python scanner/pack_brain.py --pack <pack> --dest <empty-folder>
python scanner/walk_test.py <pack>
```

A multi-step process is a numbered folder: `sequences/<process>/01_name/CONTEXT.md`. Both packers copy that file only, and only when it is present. `output/` and every other file in the step stay in the source. `manifest.sequences` lists the steps when any were packed. The slug in that list is the name without the `01_` prefix. Two step folders in one process that share a number stop the pack and name the folders, even when one has no `CONTEXT.md`. Step `00` is rejected. A step folder whose name starts with a digit but is not `NN_slug` is an error. Gaps such as 01, 02, 05 keep that order.

The walk test reads the pack and does not write. It checks every manifest sha256, checks that STOP.json is the first entry in the manifest read list, and prints the birth line, the growth counts, and the sequence steps. A step `CONTEXT.md` on disk that is not in the manifest fails the walk, and so does a listed step that is missing.

`--router` writes a short `AGENTS.md` pointer when the pack will not already contain one. A Hermes home and a portable source keep their own `AGENTS.md` on disk and still get the pointer in the pack. A builder that packs the source `AGENTS.md` keeps that file. The portable pointer does not name `START.md`.

```bat
python cortex_pack.py --router <skills-folder>
python scanner/pack_brain.py --router --home <home> --out <pack>
```

`scanner/restructure.py` reads an existing folder and writes a proposal outside it. It does not move or delete anything, and it will not write through a symlink or a hard link. A file is catalog, contract, factory, product, dead, or unknown. Unknown means the rules could not place it, and the destination says Ray decides. Dead is only an exact duplicate of a visible file or an obvious backup name, and the proposal states the evidence. A year in parentheses is not a numbered copy. A phone in a file name keeps a short hash so two scrubbed names stay different.

```bat
python scanner/restructure.py <folder> --out <proposal-dir>
```

## Setup

```bat
git clone https://github.com/Dnasty007/cortex.git
cd cortex
pip install -r requirements.txt
cd ..
mkdir pack-here
cd pack-here
python ..\cortex\cortex_pack.py <skills-folder>
```

`requirements.txt` installs nothing. The Python code uses the standard library only. `<skills-folder>` is a folder that contains at least one `SKILL.md`. The pack is written in `pack-here` because the clone contains a `skills` directory, and a pack folder created inside it is refused. Run the pack command from outside the clone, because the clone itself contains a skills directory and cortex_pack.py will refuse a pack folder created inside it.

Cortex is for teams running agents across Claude, Grok, Kimi, and others who need one shared source of truth. It is for robotics builders who want a robot's learned state to transfer between machines. It is for anyone who treats an agent's memory as something worth versioning.

`cortex-spec-1` is frozen at tag `cortex-spec-1` on main. It survived cold reads from Claude, Grok, Hermes, and Kimi K2 — twenty-two gaps found and resolved across multiple rounds. The open-questions section lists the remaining known limitations honestly rather than hiding them.

The canonical document is [CORTEX-SPEC.md](CORTEX-SPEC.md). `scanner/pack_brain.py` is the sealed builder and installer. `cortex_pack.py` is the portable builder. [scripts/brain-query.mjs](scripts/brain-query.mjs) lists paths and headers from a brain without printing file bodies. A sealed pack also writes that script at the brain root. The tests include [scanner/pack_brain_test.py](scanner/pack_brain_test.py).

Contributions and issues go through the spec first. The format is the contract, and code follows it.

Copyright Ray. All rights reserved. See [LICENSE](LICENSE).
