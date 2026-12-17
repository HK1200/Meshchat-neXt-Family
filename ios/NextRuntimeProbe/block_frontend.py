"""Disclose local deletion before each native neXt block action."""
import json
from pathlib import Path
import re

# The release ZIP is pinned in test-simulators.sh. English is in the shared
# chunk. The other locales are lazy-loaded, including Brazilian Portuguese.
WARNINGS = {
    "shared-async": "This permanently deletes matching contacts and message history from this device.",
    "de": "Dadurch werden zugehörige Kontakte und Nachrichtenverläufe dauerhaft von diesem Gerät gelöscht.",
    "es": "Se eliminarán permanentemente de este dispositivo los contactos y los historiales de mensajes asociados.",
    "fi": "Tämä poistaa liittyvät yhteystiedot ja viestihistorian pysyvästi tältä laitteelta.",
    "fr": "Les contacts et les historiques de messages associés seront définitivement supprimés de cet appareil.",
    "it": "I contatti e le cronologie dei messaggi associati verranno eliminati definitivamente da questo dispositivo.",
    "ja": "関連する連絡先とメッセージ履歴がこの端末から完全に削除されます。",
    "ko": "관련 연락처와 메시지 기록이 이 기기에서 영구적으로 삭제됩니다.",
    "nl": "Hiermee verwijder je de bijbehorende contacten en berichtgeschiedenis definitief van dit apparaat.",
    "pl": "Powiązane kontakty i historia wiadomości zostaną trwale usunięte z tego urządzenia.",
    "pt-br": "Os contatos e os históricos de mensagens associados serão excluídos permanentemente deste dispositivo.",
    "ru": "Связанные контакты и история сообщений будут безвозвратно удалены с этого устройства.",
    "tr": "İlgili kişiler ve mesaj geçmişi bu cihazdan kalıcı olarak silinecek.",
    "uk": "Пов’язані контакти та історію повідомлень буде назавжди видалено з цього пристрою.",
    "zh": "此操作将从此设备永久删除相关联系人和消息记录。",
}
KEYS = ("banish_confirm", "banish_identity_confirm", "block_node_confirm", "bulk_block_confirm")
# The bundler leaves some property names unquoted. Only alter string values.
PROMPT = re.compile(
    r'(?<![\w$])(?P<quote>"?)(?P<key>' + "|".join(KEYS) +
    r')(?P=quote):(?P<value>"(?:[^"\\]|\\.)*")'
)


def rewrite(source, warning):
    matches = list(PROMPT.finditer(source))
    if sorted(m["key"] for m in matches) != sorted(KEYS) or warning in source:
        raise ValueError("Review the pinned iOS block prompts before staging")

    def append_warning(match):
        # Keep JavaScript escapes (including escaped apostrophes) verbatim.
        original = match["value"][1:-1]
        if not original.strip():
            raise ValueError("Missing iOS block prompt")
        return match[0][:-1] + " " + json.dumps(warning, ensure_ascii=False)[1:]

    return PROMPT.sub(append_warning, source)


def stage(frontend):
    pending = {}
    for locale, warning in WARNINGS.items():
        files = list((Path(frontend) / "assets").glob(f"{locale}-*.js"))
        if len(files) != 1:
            raise ValueError(f"Review the pinned iOS locale bundle for {locale}")
        path = files[0]
        pending[path] = rewrite(path.read_text(encoding="utf-8"), warning)
    for path, source in pending.items():
        path.write_text(source, encoding="utf-8")


if __name__ == "__main__":
    import sys
    stage(sys.argv[1])
