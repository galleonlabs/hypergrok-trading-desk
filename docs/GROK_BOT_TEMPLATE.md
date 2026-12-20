# Grok Bot template

No shared template is published. Grok Bot users install from the [pinned setup prompt](../README.md#start), which reads the same tagged instructions.

A share link stops working when the Bot that published it is removed, and three links were lost that way between November and December 2026. Some shares of releases 1.4 to 1.7 still open; do not add them, because they install superseded instructions. `template/grok-bot.json` is kept in step with each release, at status `ready-to-publish`, so that a template can be published again on purpose. Receipts for the earlier shares are in [an earlier version of this page](https://github.com/galleonlabs/hypergrok-trading-desk/blob/57d4d7b2f6ccd194a451dc2d70620ffe690cce44/docs/GROK_BOT_TEMPLATE.md).

## What a share carries

`template/grok-bot.json` records the public profile, the source release, the avatar, the skill the share exports (`templateSkillNames`) and the hashes of all seventeen skills that setup must install (`skills`).

- **One profile and one skill.** The share holds the Desk Lead and `hypergrok-bootstrap`. **Start the desk.** then fetches the pinned release and installs the rest. Grok Bot limits a share's inline recipe to 100,000 characters and the full set is longer.
- **No plugins, memories or routines.** A new user should not meet a connector prompt, inherit an author's context or start unattended work.
- **The default avatar.** A share exports geometric avatars only, so the mascot image stays with the release.

## Author the template

Use a fresh Grok Bot named **HyperGrok Desk Lead**. Copy `name`, `title` and `description` from the manifest, then add the skill named in `templateSkillNames` from its pinned `path`. Do not paraphrase the skill or replace its body with a link. The description must contain the exact `source.release`, so that a check can spot a stale public template.

Grok Bot stores a skill's name and description separately and rebuilds the YAML wrapper. Its content field rejects text that starts with `---`, and it drops `license` and `metadata`. Copy the name and description unchanged, and supply all the Markdown after the closing frontmatter line, without the leading blank lines and the final newline. Keep everything inside the body as it is.

The stored skill is therefore not byte-identical to `SKILL.md`. The hashes in the manifest verify the pinned checkout. To verify the stored copy, read it back from Grok Bot and compare its name, description and body with the source. What you supplied proves nothing about what was stored.

Before you share, confirm the inventory is one Desk Lead profile, one `hypergrok-bootstrap` skill, and no plugins, memories or routines. Leave out conversation history, private files, account details and secrets. Then run `bash scripts/check.sh`.

## Publish

1. Open the share's Context panel. It must hold the reviewed bootstrap instructions and no other skill. Read the stored skill back and compare it.
2. Share the Bot publicly and copy its `https://x.ai/bot/<id>` link.
3. In the manifest, set the status to `published` and add the link as `publicShareUrl`. Put the same link in `README.md` and `docs/FAQ.md`. The check fails if it is missing from either.
4. Signed out, open the link. It must show **HyperGrok Desk Lead**, the manifest description and **Add to Grok Bot**, with nothing private.
5. Run the live check, now and whenever the link is advertised:

   ```bash
   python3 scripts/check_public_template.py --live
   ```

Keep the publishing Bot: deleting it deletes the template and breaks the link. **Hide from sidebar** puts it away, and **Update template** in its Share menu publishes changes to the same link. [Grok Bot sharing and deletion](https://docs.x.ai/grok-bot/bots)

## Test a clean install

Add the template as a new Bot and send exactly:

> Start the desk.

A passing result has:

1. the release tag and commit from the manifest
2. a live, timestamped Opening Bell from public Hyperliquid `/info`
3. seven named Bots, or exact manual cards for any that could not be created
4. seventeen unique skills, each reported as `template`, `installed` or `pointer`, with no `mismatch`
5. a private Trading Floor with the six floor Bots, or the exact manual step
6. a passing desk doctor and all five role checks
7. readback of every skill's name, description and body, evidence for each role's standing instructions, and the recorded Bot, Floor and member IDs
8. this sentence: **Setup stayed read-only: no key requested and no order created or sent.**

Do not call the template a zero-interaction installer. **Add to Grok Bot** creates the Desk Lead and **Start the desk.** runs the setup: one click and one message.
