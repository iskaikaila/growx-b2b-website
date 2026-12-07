# GrowX local website skill

Give a coding agent the standalone package and a product brochure, then ask it to build a local B2B website. The agent reads SKILL.md, extracts merchant facts and runs the bundled Python preview and inquiry inbox.

[Download the local skill package](../packages/growx-local-site.zip). To reproduce it from the repository root:

    python tools/package_local_skill.py packages/growx-local-site.zip

The package targets a local agent with file access, document-reading capability and Python 3.9+. It includes the generator, preview server, inbox, schema and templates. Python dependencies are listed in the included requirements file. All business data and preview output belong in the merchant's workspace.
