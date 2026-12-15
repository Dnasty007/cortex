# CORTEX-SPEC

format: cortex-spec-1
reader: any AI agent loading a Cortex brain
writer: cortex_pack.py or scanner/pack_brain.py

## layout

root: the brain folder
skills: skills/<category>/<name>/SKILL.md
memory: memories/MEMORY.md and memories/USER.md
jobs: absent. Job files stay in the source. A pack must not contain a jobs directory.
profiles: absent. Profile files stay in the source. A profiles directory marks a live Hermes home.
growth_pending: growth/pending/<id>.md
growth_accepted: growth/accepted/<id>.md
growth_closed: growth/closed/<id>.md
growth_closed.use: rejected notes
growth_dirs: growth/pending, growth/accepted, and growth/closed
growth_dirs.present: all three directories are always present in a pack
growth_dirs.creator: both builders create them if they are absent
growth_dirs.birth: empty at birth. Neither builder writes notes into them. The receiving agent writes the notes.
kept: growth/kept.md
kept.portable: cortex_pack.py writes growth/kept.md. The first line is "Kept notes, in order. Read each file under growth/accepted/." The cortex fence follows that line. It is a growth ledger. It is not listed in manifest.files.
kept.sealed: scanner/pack_brain.py does not write growth/kept.md.
kept.format: after a human accepts a note, one id per line, oldest first.
kept.contract: kept.md is absent from the contract body. The contract body is built from manifest.files, and this file is not one of those entries. Birth and Place check manifest.files. An accepted id changes kept.md and does not change those checks.
stop: STOP.json
ask: ASK.json
ask.path: the brain root
ask.optional: ASK.json is the canonical store of questions when the sealed builder writes it. The agent reads ASK.json. ASK.md is not required for loading. cortex_pack.py does not write ASK.json.
ask.schema: a JSON object with keys advice, for, format, held, home, instruction_files, jobs_left_behind, lines_stripped, loader, rules_only, skill_titles, titles_more, and cortex. format is the string cortex-ask-1. voice is present when a voice line was found. There is no questions array.
manifest: manifest.json
birth: BIRTH.md
birth.path: the brain root
birth.role: the birth ritual
birth.first_load: verify every sha256 in manifest.files[] against the actual file bytes on disk, confirm STOP.json is the first entry in manifest.read_list, and state that nothing starts itself. The manifest itself has no self-checksum and is not verified.
grow: GROW.md
grow.path: the brain root
grow.role: growth instructions
grow.rule: all memory changes go through growth/pending as notes with a From line. Never edit memories/MEMORY.md directly. Only a human accepts or rejects.
handoff: HERMES-HANDOFF.md
handoff.path: the brain root
handoff.optional: only present when the source agent had a handoff file
handoff.region: brainstem
handoff.header: a cortex header
ask_text: ASK.md
ask_text.role: a human-readable rendering of the questions in ASK.json, for display. scanner/pack_brain.py writes this file. cortex_pack.py does not write ASK.md. The read order names ASK.json only.
start: START.md
start.role: how to point the agent at this folder. scanner/pack_brain.py writes this file. cortex_pack.py does not.
install: INSTALL.txt
install.role: the install note. Place copies it beside the brain. scanner/pack_brain.py writes this file. cortex_pack.py does not.
query_script: brain-query.mjs
query_script.role: lists paths and headers. It does not print file bodies. scanner/pack_brain.py writes this file. cortex_pack.py does not.

layout.notes: Each skill copy is only SKILL.md. Files beside a skill stay in the source. memory files are copied only when the source folder has them. cortex_pack.py packs skills from the folder it is given. scanner/pack_brain.py may also write ASK.md, START.md, INSTALL.txt, and brain-query.mjs.
sequences: sequences/<process>/<NN>_<slug>/CONTEXT.md
sequences.pack: both builders copy that CONTEXT.md and no other file in the step. output/ and every other step file stay in the source.
sequences.process: lowercase words separated by hyphens.
sequences.step: NN is 01 through 99. Step 00 is rejected. A step folder whose name starts with a digit but is not NN_slug is an error, and the error names that folder. The slug is lowercase words separated by hyphens. Order is the number. A gap, such as 01 then 02 then 05, keeps that order.
sequences.duplicate: two step folders in one process with the same NN are an error, even when one of them has no CONTEXT.md. Both builders and the walk test stop and name each folder. A CONTEXT.md is packed only when that file is present.
sequences.header: type guide. brain-region frontal-l. The skill field is empty.
sequences.index: manifest.sequences when at least one step is packed. The key is absent when there are none. Each process has name and steps. Each step has order, slug, path, and sha256. The slug does not include the NN_ prefix.
sequences.contract: a packed CONTEXT.md is a manifest.files row, so its path, bytes, and sha256 are in the contract body. manifest.sequences is not a contract body key.
context.headings: CONTEXT.md has the headings ## Inputs, ## Process, ## Outputs, and ## Check.
context.check: Check names a person or a file. A check that is not a person may write check.md beside the output, with the first line pass or fail: and the reason. check.md stays in the source.
router: AGENTS.md
router.flag: --router on cortex_pack.py and on scanner/pack_brain.py
router.writes: the pointer when this builder will not already pack an AGENTS.md. A source AGENTS.md that this builder packs is kept unchanged. A Hermes home and a portable source do not pack their own AGENTS.md, so --router still writes the pointer and leaves the source file unchanged.
router.role: a short pointer. The read order does not change. A sealed pack still has START.md. A portable pack does not.
router.text: the sealed pointer names BIRTH.md and START.md. The portable pointer names BIRTH.md and does not name START.md. Both say the manifest read list begins with STOP.json. A packed AGENTS.md that is no longer in the home counts as gone unless the whole file is the generated pointer.

## header

fence_open: :::cortex
fence_close: :::
applies_to: markdown and plain-text files. brain-query.mjs and JSON cards are under header.code.
json_key: cortex
fields: type, skill, brain-region, version, date, dependencies
type: skill, memory, growth, growth-index, soul, rule, stop, ask, guide, gate, query, or file
skill: the skill name on a skill file. An empty string on every non-skill file.
empty.skill: an empty skill field is the line `skill: ` with one trailing space. That trailing space means the field is present and empty. A missing skill line means the field is absent.
empty.dependencies: an empty dependencies field is the line `dependencies: ` with one trailing space. That trailing space means the field is present and empty. A missing dependencies line means the field is absent.
brain-region: temporal-l, temporal-r, frontal-l, frontal-r, parietal-l, parietal-r, occipital, corpus, cerebellum, or brainstem
version: 1
date: YYYY-MM-DD
dependencies: comma-separated skill names in a text header. A JSON array under cortex.dependencies. Empty when there are none.

frontmatter.order: if YAML frontmatter is present, that block starts on line one. The cortex fence comes after its closing ---. A file that starts with the line "Cortex note." keeps that note through the first blank line, and the fence follows the blank line. Every other file with no frontmatter gets the fence after its first line. A one-line file gets a newline, then the fence.
header.code: the :::cortex fence applies to markdown and plain-text files. scanner/pack_brain.py writes brain-query.mjs with that fence inside a JavaScript block comment. The file opens with `/*`, then the fence, then `*/`, then the script. cortex_pack.py does not write brain-query.mjs. JSON cards and gate files carry the fields under the cortex key instead of a text fence.

header.regions: memories/MEMORY.md is temporal-l. memories/USER.md is temporal-r. A growth note is temporal-l. A skill is frontal-l or frontal-r. Categories are sorted. The category index is zero-based. Even indexes are frontal-l. Odd indexes are frontal-r. SOUL.md, CLAUDE.md, and AGENTS.md are corpus. STOP.json, ASK.json, BIRTH.md, GROW.md, and HERMES-HANDOFF.md are brainstem.

header.example:

:::cortex
type: skill
skill: demo
brain-region: frontal-l
version: 1
date: 2026-10-28
dependencies: other
:::

header.json_example:

{"cortex": {"type": "stop", "skill": "", "brain-region": "brainstem", "version": "1", "date": "2026-10-28", "dependencies": []}}

## manifest

file: manifest.json
format: cortex-pack-2
manifest.format: the top-level key format on manifest.json. The value is the string cortex-pack-2. It is not a field of manifest.files[]. This document's format is cortex-spec-1.
checksum: sha256 of the file bytes, lowercase hex, 64 characters
manifest_checksum: none. The manifest is the index.
manifest.self: manifest.json does not list itself.

neuron: a file present in the pack at build time that appears in manifest.files. A growth note written after birth is not a neuron. It is tracked only in manifest.growth.pending or manifest.growth.accepted.
manifest.files[]: path, bytes, sha256, redactions, type, skill, brain-region, version, date, dependencies
manifest.regions[]: id, files
manifest.skills[]: name, path, sha256, brain-region, version, date, dependencies, description
manifest.growth.pending[]: path, bytes, sha256, type, skill, brain-region, version, date, dependencies
manifest.growth.accepted[]: path, bytes, sha256, type, skill, brain-region, version, date, dependencies
manifest.jobs: []
manifest.profiles: []
read_list: an array on manifest.json. The first entry is STOP.json. Later entries, for files that are present, are ASK.json, BIRTH.md, GROW.md, HERMES-HANDOFF.md, the soul files in alphabetical order, memories/MEMORY.md, memories/USER.md, skills in manifest.files order, then sequence CONTEXT.md files in step order. The walk test checks that the first entry is STOP.json. It does not claim an agent has already read the file.
read_list.contract: read_list is not a contract body key. The contract key read stays the string full-file.
read_list.old: a pack built before this field still installs. Place checks the file bytes. The walk test reports that the read list is missing.

manifest.notes: description is the skill description after redaction, clipped to 200 characters. Which extra manifest fields exist depends on the builder. See builders.

contract: a string on a sealed pack. The SHA-256 hex digest of the contract body. A portable pack omits it.
contract.body: one JSON object, serialized with keys sorted, separators comma and colon, and non-ASCII kept as characters. No trailing newline.
contract.body.keys: files, home, jobs_left_behind, pattern_sha256, read
contract.files: each manifest.files entry contributes path, bytes, and sha256 only, in the order those entries already have. The list is not sorted again.
contract.home: the sealed builder writes a home kind: hermes, claude, cursor, agents, or skills. It is not a filesystem path. A portable pack has no contract body, so it has no home value there.
contract.jobs_left_behind: an integer count of jobs left in the source, or 0. It is not a list of paths.
contract.read: the string full-file
contract.spaces: no space after a comma or a colon
contract.unicode: non-ASCII characters stay as characters. They are not escaped as uXXXX sequences.
pattern_sha256: the SHA-256 hex digest of the secret pattern, the email pattern, and the phone pattern, in that order, joined by newlines. The list is not sorted. This digest is an input inside the contract body. It is not a hash of the contract body. Place compares it to the local pattern lock. A mismatch refuses the install.
contract.same: two sealed packs match when their file order, path, bytes, sha256, home, jobs_left_behind, pattern_sha256, and read match. Place rejects a contract string that is not the digest of that body.
contract.growth: the contract body does not include the growth lists. Rewriting those lists does not change the contract.

## builders

portable: cortex_pack.py
portable.role: builder only. It does not install.
portable.command: python cortex_pack.py <skills-folder>
portable.pack: unsealed. Checksums and headers. No pattern_sha256. No contract.
portable.place: refused. Place will not install this pack.
sealed: scanner/pack_brain.py
sealed.role: sealed builder and installer
sealed.build: python scanner/pack_brain.py --home <home> --out <pack>
sealed.pack: adds pattern_sha256 and contract so the pack passes Place install checks
place: python scanner/pack_brain.py --pack <pack> --dest <empty-folder>
place.dest: the destination must be empty
sealed.place: accepted when the destination is empty and the pack is sealed
query: brain-query.mjs
query.packs: portable or sealed. Readers use brain-query.mjs on either.
walk: python scanner/walk_test.py <pack>
walk.readonly: the script does not write, accept a note, or start an agent.
walk.checksum: every sha256 in manifest.files[] is compared to the file bytes.
walk.stop: STOP.json is the first entry in manifest.read_list.
walk.duplicate: a repeated NN names the folders and the script exits 1. A step numbered 00, or a step folder whose name starts with a digit but is not NN_slug, does the same.
walk.sequences: a step CONTEXT.md on disk that is not in manifest.files fails the walk. A step listed in manifest.files and missing on disk fails the walk. When manifest.sequences is present, its order, slug, path, and sha256 are checked against the packed file, and a step listed there but missing also fails the walk.
walk.report: the birth line, the pending count, the accepted count, and each sequence step. A missing check.md is reported as no check file. That report is not a failure.
walk.headings: a packed CONTEXT.md without ## Inputs, ## Process, ## Outputs, and ## Check fails the walk.

## query

tool: brain-query.mjs
query.region: a region name without a suffix matches every region with that prefix. temporal matches temporal-l and temporal-r. frontal matches frontal-l and frontal-r. The same rule applies to the other region names.
query.exact: a full region id, such as temporal-l, matches only that id.

## inputs

portable.source: a folder of SKILL.md files
sealed.source: an agent home
generated: STOP.json, BIRTH.md, and GROW.md
generated.by: cortex_pack.py and scanner/pack_brain.py
generated.rule: both packers write these three files into the pack. They do not read them from the source. A missing source copy is not an error. Neither packer fails for that, and neither packer names a missing file.

## pattern lock

tool: scanner/pack_brain.py
required: before a build or an install
path: ~/.cortex/pattern.lock
override: the CORTEX_PATTERN_LOCK environment variable, when it is set, replaces that path
line: one line. The SHA-256 hex digest of the canonical pattern list.
pattern_list: the secret pattern, the email pattern, and the phone pattern in scanner/pack_brain.py, joined by newlines
missing: the program exits with an error that names the lock path
mismatch: the program exits with an error that names the lock path
init: python scanner/pack_brain.py --init-lock
init.writes: the hash of the pattern list in this repo, at the lock path
init.present: if that file already holds the same hash, it is left in place. If it holds a different hash, the program exits and does not overwrite it.
issuer: Ray issues the lock for his machines
public.reference: the hash --init-lock writes from this repo. That hash is the public reference.
portable: cortex_pack.py does not read the pattern lock

## growth

id: eight lowercase hex characters
id.format: 8 characters from 0-9 and a-f
id.length: 8
one_note: one file
pending_body: a cortex header, then the line From: <who>, then a blank line, then the note
pending_path: growth/pending/<id>.md
accept: a person accepts the note in Cortex. The file moves to growth/accepted/<id>.md. The id is appended once to growth/kept.md.
reject: the file moves to growth/closed/<id>.md. It is not added to growth/kept.md.
agent_accept: refused. The receiving agent cannot accept its own note.
memory_file: do not edit memories/MEMORY.md to grow. Write a pending note instead.
kept_header: the banner line is "Kept notes, in order. Read each file under growth/accepted/." cortex_pack.py writes that line first and the cortex fence after it. When the file is missing and Cortex creates it on the first accept, the cortex fence comes first and the banner follows. Accepted ids follow, one per line, oldest first.
growth.mutable: after a pack is sealed, growth/pending, growth/accepted, and growth/closed may change
growth.dirs: both builders create empty growth/pending, growth/accepted, and growth/closed if they are absent. Neither builder writes notes into them. Place creates the same three directories if they are absent.
growth.create: the receiving agent writes the notes. The builder does not.
manifest.snapshot: manifest.files[] is the snapshot taken at build time. Each sha256 is the file bytes at that build. Growth does not rewrite those rows.
manifest.growth: when Cortex saves, accepts, or rejects a note, it rewrites manifest.growth.pending and manifest.growth.accepted. It does not list growth/closed. That rewrite does not change the contract body.
checksum.scope: the checksum check covers the files that were in the pack at build time
checksum.install: Place checks every file listed in manifest.files. A listed file that is missing or has mismatched bytes refuses the install, and Place writes nothing. It does not log and skip that file.
place.extra_pack: a file in the pack that is absent from manifest.files is not installed and does not refuse Place. A growth note written after the build is in that group when it is not in manifest.files.
place.extra_dest: the destination must be empty. An extra file already in the destination refuses the install.

## handoff

file: HERMES-HANDOFF.md
source: the Hermes handoff file read by Cortex
path: the brain root
header: a cortex header
brain-region: brainstem
fields: last_grok, itch, last_awake
last_grok: string. The last Grok job id that touched the brain. Not a live session.
itch: string. The open itch id.
last_awake: string. The UTC timestamp the source agent last ran. Format YYYY-MM-DDTHH:MM:SSZ.
lines_after: standing rules may follow the three fields as plain lines. They are not extra keys and they do not carry a cortex header.

handoff.example:

last_grok: cortex-explain-001
itch: cortex-unique-001
last_awake: 2026-10-18T08:26:00Z

## safety

stop.format: cortex-stop-1
stop.loader: false
stop.stops_tools: false
stop.schema: a JSON object
stop.keys: cortex, do_not_schedule, for, format, gate, held, holes, jobs_left_behind, loader, refuse, rules_only, stops_tools
stop.cortex: an object with type, skill, brain-region, version, date, and dependencies
stop.gate: an object with file, binds, and does_not
stop.refuse: the instruction string to the agent. There is no message key.
stop.effect: STOP.json does not stop a send, a push, or a delete. It does not stop a tool. The refuse string tells the agent to stop and ask first.
stop.read_order: Read STOP.json, then ASK.json, then BIRTH.md, then GROW.md, then HERMES-HANDOFF.md, then the soul files, then the memory files, then the skills. ASK.json is optional. HERMES-HANDOFF.md is optional and is present only when the source agent had a handoff file.
read.ask: immediately after STOP.json. The read order names ASK.json only. ASK.md is not part of loading.
read.soul: soul files sorted alphabetically. AGENTS.md, then CLAUDE.md, then SOUL.md, for the files that are present.
read.memory: memories/MEMORY.md before memories/USER.md.
read.skills: skills are read in the order they appear in manifest.files.
redaction.secret: api keys, secrets, passwords, tokens, bearer tokens, private keys, and known key prefixes are replaced with `[redacted]`
redaction.email: replaced with `[email]`
redaction.phone: replaced with `[phone]`
redaction.names: a path part that matches those patterns is renamed to redacted- plus the first 8 hex characters of the SHA-256 of that part. The file is still copied.
redaction.proof: a clean pattern match is not proof that every secret was found
refuse.live: do not install into a folder that already looks like an agent home
refuse.inside: do not install into a folder inside a live agent home
refuse.beside: do not install into a folder beside a live agent home
refuse.empty: the destination must be empty
refuse.root: do not use a drive root
live.markers: SOUL.md, memories/USER.md, memories/MEMORY.md, CLAUDE.md, AGENTS.md, a skills directory, config.yaml, a profiles directory, .claude, .cursor, .agents, .hermes, or a secret-shaped file name
live.check: Place checks the destination folder itself, every parent up to the drive root, and the destination's immediate siblings.
live.exempt: a sibling is not treated as a live home when it contains manifest.json whose top-level format is cortex-pack-2 and a BIRTH.md file, and it has no secret-shaped name. The destination itself is not exempt. The check reads that format field.
live.secret: a secret-shaped name is one of auth.json, .env, .env.local, credentials.json, client_secret.json, secrets.json, or id_ed25519.
source: read only. The source folder is not modified.
start: nothing in the pack starts itself

## restructure

command: python scanner/restructure.py <folder> --out <proposal-dir>
readonly: the script does not modify the source. It does not move, delete, or pack a file.
out: the proposal directory sits outside the source. The script writes proposal.md there. It refuses when proposal.md is a symlink or a hard link. It writes a temporary file in that folder and then replaces proposal.md.
roles: catalog, contract, factory, product, dead, unknown
unknown: a file with no confident rule is unknown. Its destination is the text Ray decides.
dead: dead is only an exact sha256 duplicate of an earlier visible file, or a name that is an obvious backup or old copy. The proposal states that evidence. The file is not deleted.
dead.duplicate: paths are sorted. A hidden file or a symlink is not the kept file. A visible file is not marked dead because it matches a hidden file or a symlink. The first other file keeps its role. Each later visible file with the same sha256 is dead, and the evidence names the kept path.
dead.backup: a name ending in .bak, .backup, .old, .orig, or ~. A stem ending in copy, backup, (old), or a space plus a parenthesized copy number from 1 to 99. A year in parentheses, such as (2024), is not a numbered copy.
catalog: a root README.md, AGENTS.md, CLAUDE.md, SOUL.md, GEMINI.md, START.md, BIRTH.md, GROW.md, INDEX.md, or _index.md.
contract: a file named CONTEXT.md.
factory: a file named SKILL.md. The suggested destination is skills/<category>/<name>/SKILL.md.
product: a file inside a folder named output, or a check.md in a numbered step. The destination says left behind.
sequence.suggest: a CONTEXT.md already inside <process>/<NN_slug>/ is suggested at sequences/<process>/<NN_slug>/CONTEXT.md. A repeated NN is not given a destination. The proposal names both folders and says Ray decides.
hidden: a directory whose name starts with a dot is not walked.
scrub: the proposal text is scrubbed with the same secret, email, and phone patterns as a pack. A phone in a path is rewritten with a short hash of that path so two scrubbed names stay different.

## open questions

frontmatter.first_line: answered above. The packer does not leave this choice open.
category.sort: categories are sorted with Unicode case folding. The order is not locale-dependent. Even indexes are frontal-l. Odd indexes are frontal-r. The index is zero-based.
date.format: YYYY-MM-DD, the UTC day of the pack
dependencies.syntax: comma-separated skill names in a text header. A JSON array under cortex.dependencies.
redactions.format: an integer on each manifest.files entry. It counts secret, email, and phone replacements in that file.
handoff.rules: standing rules are plain lines after the three fields. They do not carry a cortex header.
growth.collision: the writer draws a new 8-hex id when that file already exists, and it tries up to 5 draws. It does not overwrite an existing note.
birth.mismatch: Place refuses the install and writes nothing. It does not log the mismatch and skip the file.
growth.source: cortex_pack.py packs SKILL.md files. It does not copy notes already in growth/pending, growth/accepted, or growth/closed. Those directories are created empty, and it writes growth/kept.md itself.
