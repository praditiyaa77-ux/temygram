import os, re, sys
from pathlib import Path

root = Path(sys.argv[1])
profile = root / "TMessagesProj/src/main/java/org/telegram/ui/ProfileActivity.java"
src = profile.read_text(encoding="utf-8")

def sub(old, new, count=1):
    global src
    found = src.count(old)
    if found != count:
        sys.exit(f"Patch gagal: ketemu {found}x (harusnya {count}x): {old!r}")
    src = src.replace(old, new)

# deklarasi dan reset
sub("    private int usernameRow;\n", "    private int usernameRow;\n    private int idRow;\n")
sub("        usernameRow = -1;\n", "        usernameRow = -1;\n        idRow = -1;\n")
# tab Pengaturan (akun sendiri)
sub("                numberRow = rowCount++;\n", "                numberRow = rowCount++;\n                idRow = rowCount++;\n")
# profil user lain, bot, dan My Profile
sub("                infoStartRow = rowCount;\n", "                infoStartRow = rowCount;\n                idRow = rowCount++;\n")
# grup dan channel
anchor = """            if (actionsView == null) {
                if (infoHeaderRow != -1) {
                    notificationsDividerRow = rowCount++;"""
sub(anchor, "            idRow = rowCount++;\n" + anchor)
# tipe tampilan
sub("position == numberRow || position == birthdayRow) {\n                return VIEW_TYPE_TEXT_DETAIL;",
    "position == numberRow || position == birthdayRow || position == idRow) {\n                return VIEW_TYPE_TEXT_DETAIL;")
# isi baris
sub("                    if (position == birthdayRow) {\n",
    """                    if (position == idRow) {
                        detailCell.setTextAndValue(getProfileIdText(), "ID (ketuk untuk salin)", false);
                    } else if (position == birthdayRow) {
""")
# bisa diklik di tab Pengaturan
sub("position == starsRow || position == tonRow || position == linkedCommunityRow;",
    "position == starsRow || position == tonRow || position == linkedCommunityRow || position == idRow;")
# aksi klik
sub("            } else if (position == usernameRow) {\n                processOnClickOrPress(position, view, x, y);\n",
    """            } else if (position == idRow) {
                AndroidUtilities.addToClipboard(getProfileIdText());
                android.widget.Toast.makeText(getParentActivity(), "ID disalin", android.widget.Toast.LENGTH_SHORT).show();
            } else if (position == usernameRow) {
                processOnClickOrPress(position, view, x, y);
""")
# animasi daftar
sub("            put(++pointer, usernameRow, sparseIntArray);\n",
    "            put(++pointer, usernameRow, sparseIntArray);\n            put(++pointer, idRow, sparseIntArray);\n")
# format ID
sub("    private void updateRowsIds() {\n",
    """    private String getProfileIdText() {
        if (userId != 0) {
            return String.valueOf(userId);
        }
        TLRPC.Chat chat = getMessagesController().getChat(chatId);
        if (ChatObject.isChannel(chat)) {
            return String.valueOf(-1000000000000L - chatId);
        }
        return String.valueOf(-chatId);
    }

    private void updateRowsIds() {
""")
profile.write_text(src, encoding="utf-8")

# api_id / api_hash milik sendiri
api_id, api_hash = os.environ.get("API_ID", ""), os.environ.get("API_HASH", "")
if not re.fullmatch(r"\d+", api_id) or not re.fullmatch(r"[0-9a-f]{32}", api_hash):
    sys.exit("Secret API_ID / API_HASH kosong atau salah format")
vars_file = root / "TMessagesProj/src/main/java/org/telegram/messenger/BuildVars.java"
v = vars_file.read_text(encoding="utf-8")
v, a = re.subn(r"APP_ID = \d+;", f"APP_ID = {api_id};", v)
v, b = re.subn(r'APP_HASH = "\w+";', f'APP_HASH = "{api_hash}";', v)
if a != 1 or b != 1:
    sys.exit("BuildVars.java berubah, patch API gagal")
vars_file.write_text(v, encoding="utf-8")

# cukup arm64 supaya build lebih cepat
gradle = root / "TMessagesProj_App/build.gradle"
g = gradle.read_text(encoding="utf-8")
g = g.replace('abiFilters "armeabi-v7a", "arm64-v8a", "x86", "x86_64"', 'abiFilters "arm64-v8a"')
gradle.write_text(g, encoding="utf-8")
print("Patch sukses")
