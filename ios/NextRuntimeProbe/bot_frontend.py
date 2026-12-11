# SPDX-License-Identifier: 0BSD
"""Explain native background limits in the pinned Bots interface."""
import json
import re
from pathlib import Path
import sys

NOTICE = "Bots run while neXt is active. iOS may pause them when the app is in the background."


def stage(folder):
    path = Path(folder) / "assets/BotsPage-CVazCcYb.js"
    source = path.read_text()
    before = 'description:e.$t("tools.bots.description")'
    if source.count(before) != 1:
        raise ValueError("The pinned Bots interface changed")
    source = source.replace(before, "description:" + json.dumps(NOTICE))
    # Keep the shipped translated titles and give icon-only controls the same
    # accessible names for VoiceOver and native on-device interaction.
    for key in ("chat_with_bot", "force_announce", "restart_bot", "stop_bot",
                "start_bot", "delete_bot", "export_identity"):
        title = 'title:e.$t("bots.' + key + '")'
        if source.count(title) != 1:
            raise ValueError("The pinned bot control changed: " + key)
        dynamic = re.search(re.escape(title) + r'.*?\],8,([A-Za-z_$][\w$]*)\)', source)
        if dynamic is None:
            raise ValueError("The pinned bot control's prop list changed: " + key)
        props = dynamic.group(1) + '=["title","onClick"]'
        if source.count(props) != 1:
            raise ValueError("The pinned bot control's dynamic props changed: " + key)
        source = source.replace(props, dynamic.group(1) + '=["title","aria-label","onClick"]')
        source = source.replace(title, '"aria-label":e.$t("bots.' + key + '"),' + title)
    path.write_text(source)


if __name__ == "__main__":
    stage(sys.argv[1])
