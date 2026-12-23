---
name: mp-privacy
description: "Protects the user's privacy: strips location and other hidden data from photos before they are uploaded to any marketplace, and deletes old buyer and seller chats and photos. Use before uploading or attaching ANY photo to a listing or chat, and for \"delete old data\", \"clean up\", \"is my location in this photo\", /mp-privacy."
---
# /mp-privacy

`python3 -I "${CLAUDE_SKILL_DIR}/privacy.py"`

- **Before every upload:** `privacy.py photo <file>...` writes clean copies to `~/.claude/marketplace/clean/`. Upload only those copies. It removes GPS, device, dates, thumbnails, captions and comments, and keeps the rotation. JPEG and PNG only; for others ask the user to send a JPEG.
- **Look at the picture too.** The tool cannot see faces, children, house numbers, plates, mail, prescriptions, screens, serial numbers, keys or a view that shows where the user lives. Ask for a new photo if any are visible.
- **Monthly, or on request:** `privacy.py purge --days 30` lists old inbox copies and photos; add `--yes` after the user agrees. Then offer to remove finished deals from the negotiator's records.
