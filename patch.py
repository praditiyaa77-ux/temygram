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

# ===== Fitur tambahan Temygram =====
def edit(path, old, new, count=1):
    f = root / path
    s = f.read_text(encoding="utf-8")
    if s.count(old) != count:
        sys.exit(f"Patch gagal di {path}: ketemu {s.count(old)}x (harusnya {count}x): {old!r}")
    f.write_text(s.replace(old, new), encoding="utf-8")

J = "TMessagesProj/src/main/java/org/telegram/"
P = J + "ui/ProfileActivity.java"
C = J + "ui/ChatActivity.java"

# DC ID di baris ID
edit(P, 'detailCell.setTextAndValue(getProfileIdText(), "ID (ketuk untuk salin)", false);',
        'detailCell.setTextAndValue(getProfileIdText(), getProfileDcText() + "ID (ketuk: salin, tahan: salin semua)", false);')
edit(P, "    private void updateRowsIds() {\n", """    private String getProfileDcText() {
        int dc = 0;
        if (userId != 0) {
            TLRPC.User user = getMessagesController().getUser(userId);
            if (user != null && user.photo != null) dc = user.photo.dc_id;
        } else {
            TLRPC.Chat chat = getMessagesController().getChat(chatId);
            if (chat != null && chat.photo != null) dc = chat.photo.dc_id;
        }
        return dc > 0 ? "DC" + dc + " - " : "";
    }

    private String getProfileFullInfo() {
        String name = "";
        String username = null;
        if (userId != 0) {
            TLRPC.User user = getMessagesController().getUser(userId);
            if (user != null) {
                name = UserObject.getUserName(user);
                username = UserObject.getPublicUsername(user);
            }
        } else {
            TLRPC.Chat chat = getMessagesController().getChat(chatId);
            if (chat != null) {
                name = chat.title;
                username = ChatObject.getPublicUsername(chat);
            }
        }
        return "Nama: " + name + (username != null ? "\\nUsername: @" + username : "") + "\\nID: " + getProfileIdText();
    }

    private void updateRowsIds() {
""")
# tahan baris ID = salin info lengkap
edit(P, "    private boolean processOnClickOrPress(final int position, final View view, final float x, final float y) {\n",
        """    private boolean processOnClickOrPress(final int position, final View view, final float x, final float y) {
        if (position == idRow) {
            AndroidUtilities.addToClipboard(getProfileFullInfo());
            android.widget.Toast.makeText(getParentActivity(), "Info disalin", android.widget.Toast.LENGTH_SHORT).show();
            return true;
        }
""")

# sembunyikan nomor HP sendiri (tampilan saja)
edit(P, 'text = PhoneFormat.getInstance().format("+" + user.phone);\n                            phoneNumber = user.phone;',
        'text = userId == getUserConfig().getClientUserId() ? "Disembunyikan" : PhoneFormat.getInstance().format("+" + user.phone);\n                            phoneNumber = user.phone;')
edit(P, """                            value = PhoneFormat.getInstance().format("+" + user.phone);
                        } else {
                            value = LocaleController.getString(R.string.NumberUnknown);""",
        """                            value = "Disembunyikan";
                        } else {
                            value = LocaleController.getString(R.string.NumberUnknown);""")
edit(J + "ui/SettingsActivity.java", 'sb.append(PhoneFormat.getInstance().format("+" + user.phone));', 'sb.append("Nomor disembunyikan");')

# menu pesan: salin ID dan teruskan tanpa nama
edit(C, "    public final static int OPTION_RETRY = 0;\n", """    public final static int OPTION_TEMY_MSG_ID = 9001;
    public final static int OPTION_TEMY_SENDER_ID = 9002;
    public final static int OPTION_TEMY_FORWARD = 9003;
    private boolean temyHideSender;
    public final static int OPTION_RETRY = 0;
""")
edit(C, """                    options.add(OPTION_FORWARD);
                    icons.add(R.drawable.msg_forward);
                }
                if (allowUnpin) {""", """                    options.add(OPTION_FORWARD);
                    icons.add(R.drawable.msg_forward);
                    items.add("Teruskan tanpa nama");
                    options.add(OPTION_TEMY_FORWARD);
                    icons.add(R.drawable.msg_forward);
                }
                if (allowUnpin) {""")
edit(C, "        if (showWelcomeMessageRevertOption(primaryMessage)) {\n", """        if (selectedObject.getId() > 0) {
            items.add("Salin ID Pesan");
            options.add(OPTION_TEMY_MSG_ID);
            icons.add(R.drawable.msg_copy);
        }
        if (selectedObject.getSenderId() != 0) {
            items.add("Salin ID Pengirim");
            options.add(OPTION_TEMY_SENDER_ID);
            icons.add(R.drawable.msg_copy);
        }

        if (showWelcomeMessageRevertOption(primaryMessage)) {
""")
edit(C, """        boolean preserveDim = false;
        switch (option) {
            case OPTION_RETRY: {""", """        boolean preserveDim = false;
        temyHideSender = option == OPTION_TEMY_FORWARD;
        if (option == OPTION_TEMY_MSG_ID || option == OPTION_TEMY_SENDER_ID) {
            long value = selectedObject.getId();
            if (option == OPTION_TEMY_SENDER_ID) {
                value = selectedObject.getSenderId();
                if (value < 0) {
                    TLRPC.Chat sender = getMessagesController().getChat(-value);
                    if (ChatObject.isChannel(sender)) {
                        value = -1000000000000L + value;
                    }
                }
            }
            AndroidUtilities.addToClipboard(String.valueOf(value));
            android.widget.Toast.makeText(getParentActivity(), "Disalin: " + value, android.widget.Toast.LENGTH_SHORT).show();
        }
        switch (option) {
            case OPTION_RETRY: {""")
edit(C, "if (!fragment.isQuote && (dids.size() > 1 ||", "final boolean temyHide = temyHideSender;\n        temyHideSender = false;\n        if (!fragment.isQuote && (temyHide || dids.size() > 1 ||")
edit(C, "getSendMessagesHelper().sendMessage(fmessages, did, false, false, notify, scheduleDate, scheduleRepeatPeriod, null, -1,",
        "getSendMessagesHelper().sendMessage(fmessages, did, temyHide, false, notify, scheduleDate, scheduleRepeatPeriod, null, -1,")

edit(C, "            case OPTION_FORWARD: {\n                if (getMessagesController().isFrozen()) {",
        "            case OPTION_TEMY_FORWARD:\n            case OPTION_FORWARD: {\n                if (getMessagesController().isFrozen()) {")

# jam sampai detik
edit(J + "messenger/LocaleController.java",
     'is24HourFormat ? getStringInternal("formatterDay24H", R.string.formatterDay24H) : getStringInternal("formatterDay12H", R.string.formatterDay12H), is24HourFormat ? "HH:mm" : "h:mm a")',
     'is24HourFormat ? "HH:mm:ss" : "h:mm:ss a", is24HourFormat ? "HH:mm:ss" : "h:mm:ss a")')

# nama app
strings = "TMessagesProj/src/main/res/values/strings.xml"
edit(strings, '<string name="AppName">Telegram</string>', '<string name="AppName">Temygram</string>')
edit(strings, '<string name="AppNameBeta">Telegram Beta</string>', '<string name="AppNameBeta">Temygram</string>')

# ikon
from PIL import Image
res = root / "TMessagesProj/src/main/res"
img = Image.open(Path(__file__).with_name("icon.jpg")).convert("RGB")
side = min(img.size)
img = img.crop(((img.width - side) // 2, (img.height - side) // 2, (img.width + side) // 2, (img.height + side) // 2))
for name, k in {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}.items():
    d = res / f"mipmap-{name}"
    for out, dp in (("ic_launcher", 48), ("ic_launcher_round", 48), ("temy_fg", 108)):
        img.resize((int(dp * k), int(dp * k)), Image.LANCZOS).save(d / f"{out}.png")
xml = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@android:color/white" />
    <foreground android:drawable="@mipmap/temy_fg" />
</adaptive-icon>
"""
for n in ("ic_launcher", "ic_launcher_round"):
    (res / "mipmap-anydpi-v26" / f"{n}.xml").write_text(xml, encoding="utf-8")
print("Fitur tambahan sukses")

# ===== Arsipkan semua chat (yang di-pin dilewati) =====
D = J + "ui/DialogsActivity.java"
anchor = """        if (isArchive()) {
            io.add(R.drawable.msg_customize, getString(R.string.ArchiveSettings),"""
edit(D, anchor, """        if (!isArchive()) {
            io.add(R.drawable.msg_archive, "Arsipkan semua chat", this::temyArchiveAll);
        }

""" + anchor)
edit(D, "    private void showItemOptions() {\n", """    private void temyArchiveAll() {
        final ArrayList<Long> ids = new ArrayList<>();
        for (TLRPC.Dialog dialog : new ArrayList<>(getMessagesController().getDialogs(0))) {
            if (dialog instanceof TLRPC.TL_dialogFolder || dialog.pinned
                    || dialog.id == getUserConfig().getClientUserId() || dialog.id == 777000
                    || getMessagesController().isPromoDialog(dialog.id, false)) {
                continue;
            }
            ids.add(dialog.id);
        }
        if (ids.isEmpty()) {
            android.widget.Toast.makeText(getParentActivity(), "Tidak ada chat untuk diarsipkan", android.widget.Toast.LENGTH_SHORT).show();
            return;
        }
        new org.telegram.ui.ActionBar.AlertDialog.Builder(getParentActivity())
                .setTitle("Arsipkan semua chat")
                .setMessage(ids.size() + " chat akan diarsipkan, termasuk yang belum dibaca. Chat yang di-pin tidak ikut.")
                .setPositiveButton("Arsipkan", (d, w) -> {
                    for (int i = 0; i < ids.size(); i += 100) {
                        getMessagesController().addDialogToFolder(new ArrayList<>(ids.subList(i, Math.min(i + 100, ids.size()))), 1, 0, null, 0);
                    }
                })
                .setNegativeButton("Batal", null)
                .show();
    }

    private void showItemOptions() {
""")
print("Arsip semua sukses")

# ===== Tahap 3: perkiraan umur akun, mode screenshot, background =====
(root / (J + "ui/TemyUI.java")).write_text('''package org.telegram.ui;

import android.content.Context;
import android.graphics.*;
import android.graphics.drawable.Drawable;
import android.net.Uri;
import android.os.Build;
import android.view.View;

import org.telegram.messenger.ApplicationLoader;
import org.telegram.ui.ActionBar.Theme;

import java.io.*;

public class TemyUI {
    private static Bitmap cache;

    private static File file() {
        return new File(ApplicationLoader.applicationContext.getFilesDir(), "temy_bg");
    }

    public static boolean blurOn() {
        return ApplicationLoader.applicationContext.getSharedPreferences("temy", Context.MODE_PRIVATE).getBoolean("blur", false);
    }

    public static void toggleBlur() {
        ApplicationLoader.applicationContext.getSharedPreferences("temy", Context.MODE_PRIVATE).edit().putBoolean("blur", !blurOn()).apply();
    }

    public static void blur(View... views) {
        boolean on = blurOn();
        for (View v : views) {
            if (v == null) continue;
            if (Build.VERSION.SDK_INT >= 31) {
                v.setRenderEffect(on ? RenderEffect.createBlurEffect(40, 40, Shader.TileMode.CLAMP) : null);
            } else {
                v.setAlpha(on ? 0.03f : 1f);
            }
        }
    }

    public static boolean saveBackground(Uri uri) {
        try (InputStream in = ApplicationLoader.applicationContext.getContentResolver().openInputStream(uri);
             OutputStream out = new FileOutputStream(file())) {
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
        } catch (Exception e) {
            return false;
        }
        cache = null;
        return true;
    }

    public static void removeBackground() {
        file().delete();
        cache = null;
    }

    private static Bitmap bitmap() {
        if (cache == null && file().exists()) {
            BitmapFactory.Options o = new BitmapFactory.Options();
            o.inJustDecodeBounds = true;
            BitmapFactory.decodeFile(file().getPath(), o);
            o.inSampleSize = 1;
            while (Math.max(o.outWidth, o.outHeight) / o.inSampleSize > 2048) o.inSampleSize *= 2;
            o.inJustDecodeBounds = false;
            cache = BitmapFactory.decodeFile(file().getPath(), o);
        }
        return cache;
    }

    public static void applyBackground(View view) {
        if (view == null) return;
        final Bitmap bmp = bitmap();
        if (bmp == null) {
            view.setForeground(null);
            return;
        }
        final Paint paint = new Paint(Paint.FILTER_BITMAP_FLAG);
        boolean dark = Theme.isCurrentThemeDark();
        paint.setXfermode(new PorterDuffXfermode(dark ? PorterDuff.Mode.SCREEN : PorterDuff.Mode.MULTIPLY));
        paint.setAlpha(90);
        view.setForeground(new Drawable() {
            @Override
            public void draw(Canvas canvas) {
                Rect b = getBounds();
                float s = Math.max(b.width() / (float) bmp.getWidth(), b.height() / (float) bmp.getHeight());
                float w = bmp.getWidth() * s, h = bmp.getHeight() * s;
                float x = b.left + (b.width() - w) / 2, y = b.top + (b.height() - h) / 2;
                canvas.save();
                canvas.clipRect(b);
                canvas.drawBitmap(bmp, null, new RectF(x, y, x + w, y + h), paint);
                canvas.restore();
            }

            @Override
            public void setAlpha(int alpha) {}

            @Override
            public void setColorFilter(ColorFilter filter) {}

            @Override
            public int getOpacity() {
                return PixelFormat.TRANSLUCENT;
            }
        });
    }

    // Tebakan kasar dari urutan ID, bukan data resmi
    public static String accountAge(long id) {
        if (id < 100000000L) return "~2013-2014";
        if (id < 400000000L) return "~2015-2017";
        if (id < 1000000000L) return "~2018-2019";
        if (id < 2000000000L) return "~2020-2021";
        if (id < 5000000000L) return "~2021";
        if (id < 6000000000L) return "~2022";
        if (id < 7000000000L) return "~2023";
        if (id < 8000000000L) return "~2024";
        return "~2024 ke atas";
    }
}
''', encoding="utf-8")

# umur akun di baris ID
edit(P, 'getProfileDcText() + "ID (ketuk: salin, tahan: salin semua)"',
        'getProfileDcText() + (userId != 0 ? "Akun " + TemyUI.accountAge(userId) + " - " : "") + "ID (ketuk: salin)"')

# terapkan saat layar dibuka
def on_resume(path, body):
    edit(path, "    public void onResume() {\n        super.onResume();\n",
         "    public void onResume() {\n        super.onResume();\n" + body)

on_resume(P, """        TemyUI.applyBackground(fragmentView);
        TemyUI.blur(avatarContainer, avatarsViewPager, nameTextView, listView);
""")
on_resume(J + "ui/SettingsActivity.java", """        TemyUI.applyBackground(fragmentView);
        TemyUI.blur(listView);
""")
on_resume(D, "        temyRefresh();\n")

# menu di layar chat
edit(D, '            io.add(R.drawable.msg_archive, "Arsipkan semua chat", this::temyArchiveAll);\n',
        """            io.add(R.drawable.msg_archive, "Arsipkan semua chat", this::temyArchiveAll);
            io.add(R.drawable.msg_customize, TemyUI.blurOn() ? "Mode screenshot: ON" : "Mode screenshot: OFF", () -> {
                TemyUI.toggleBlur();
                temyRefresh();
            });
            io.add(R.drawable.msg_customize, "Ganti background", () -> {
                Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                intent.setType("image/*");
                startActivityForResult(intent, 7741);
            });
            io.add(R.drawable.msg_clear, "Hapus background", () -> {
                TemyUI.removeBackground();
                temyRefresh();
            });
""")
edit(D, "    private void temyArchiveAll() {\n", """    private void temyRefresh() {
        TemyUI.applyBackground(fragmentView);
        if (viewPages != null) {
            for (ViewPage page : viewPages) {
                if (page != null) TemyUI.blur(page.listView);
            }
        }
    }

    @Override
    public void onActivityResultFragment(int requestCode, int resultCode, Intent data) {
        if (requestCode == 7741) {
            if (resultCode == Activity.RESULT_OK && data != null && data.getData() != null && TemyUI.saveBackground(data.getData())) {
                temyRefresh();
            }
            return;
        }
        super.onActivityResultFragment(requestCode, resultCode, data);
    }

    private void temyArchiveAll() {
""")
print("Tahap 3 sukses")

# ===== Haptic Peek (dibangun di atas preview chat bawaan) =====
delete_anchor = """        if (!isCommunityCell) {
            ActionBarMenuSubItem deleteItem = new ActionBarMenuSubItem(getParentActivity(), false, true);"""
edit(D, delete_anchor, """        if (!isCommunityCell) {
            final boolean temyArchived = dialog != null && dialog.folder_id == 1;
            if (dialogId != getUserConfig().getClientUserId() && dialogId != 777000) {
                ActionBarMenuSubItem temyArchive = new ActionBarMenuSubItem(getParentActivity(), false, false);
                temyArchive.setTextAndIcon(temyArchived ? "Unarchive" : "Archive", R.drawable.msg_archive);
                temyArchive.setMinimumWidth(160);
                temyArchive.setOnClickListener(e -> {
                    finishPreviewFragment();
                    AndroidUtilities.runOnUIThread(() -> getMessagesController().addDialogToFolder(dialogId, temyArchived ? 0 : 1, 0, 0), 150);
                });
                previewMenu[0].addView(temyArchive);
            }

            ActionBarMenuSubItem temyCopy = new ActionBarMenuSubItem(getParentActivity(), false, false);
            temyCopy.setTextAndIcon(dialogId > 0 ? "Copy User ID" : "Copy Chat ID", R.drawable.msg_copy);
            temyCopy.setMinimumWidth(160);
            temyCopy.setOnClickListener(e -> {
                long value = dialogId;
                if (value < 0 && ChatObject.isChannel(getMessagesController().getChat(-value))) {
                    value = -1000000000000L + value;
                }
                AndroidUtilities.addToClipboard(String.valueOf(value));
                android.widget.Toast.makeText(getParentActivity(), "Disalin: " + value, android.widget.Toast.LENGTH_SHORT).show();
                finishPreviewFragment();
            });
            previewMenu[0].addView(temyCopy);

            ActionBarMenuSubItem temyProfile = new ActionBarMenuSubItem(getParentActivity(), false, false);
            temyProfile.setTextAndIcon("View Profile", R.drawable.msg_openprofile);
            temyProfile.setMinimumWidth(160);
            temyProfile.setOnClickListener(e -> {
                finishPreviewFragment();
                Bundle profileArgs = new Bundle();
                if (dialogId > 0) {
                    profileArgs.putLong("user_id", dialogId);
                } else {
                    profileArgs.putLong("chat_id", -dialogId);
                }
                AndroidUtilities.runOnUIThread(() -> presentFragment(new ProfileActivity(profileArgs)), 250);
            });
            previewMenu[0].addView(temyProfile);
        }

""" + delete_anchor)

edit(D, "            final ChatActivity chatActivity1 = new ChatActivity(args);\n            if (AndroidUtilities.displaySize.x",
        """            final ChatActivity chatActivity1 = new ChatActivity(args);
            cell.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS, HapticFeedbackConstants.FLAG_IGNORE_GLOBAL_SETTING);
            if (AndroidUtilities.displaySize.x""")

# swipe ke bawah untuk menutup
A = J + "ui/ActionBar/ActionBarLayout.java"
edit(A, "            boolean passivePreview = inPreviewMode && previewMenu == null;\n",
        """            boolean passivePreview = inPreviewMode && previewMenu == null;
            if (inPreviewMode && previewMenu != null) {
                if (ev.getActionMasked() == MotionEvent.ACTION_DOWN) {
                    temyDownY = ev.getRawY();
                } else if (ev.getActionMasked() == MotionEvent.ACTION_UP && temyDownY >= 0 && ev.getRawY() - temyDownY > dp(90)) {
                    temyDownY = -1;
                    finishPreviewFragment();
                    return true;
                }
            }
""")
edit(A, "        float lastY, startY;\n", "        float lastY, startY;\n        private float temyDownY = -1;\n")
print("Haptic Peek sukses")

# ===== Package sendiri supaya bisa berdampingan =====
import json, copy
NEW_PACKAGE = "com.temygram.app"
edit("gradle.properties", "APP_PACKAGE=org.telegram.messenger\n", f"APP_PACKAGE={NEW_PACKAGE}\n")
edit("TMessagesProj_App/build.gradle", '            applicationIdSuffix ".beta"\n', "")
for rel in ("TMessagesProj_App/google-services.json", "TMessagesProj/google-services.json"):
    f = root / rel
    data = json.loads(f.read_text(encoding="utf-8"))
    client = copy.deepcopy(data["client"][0])
    client["client_info"]["android_client_info"]["package_name"] = NEW_PACKAGE
    data["client"].append(client)
    f.write_text(json.dumps(data, indent=2), encoding="utf-8")
print("Package baru:", NEW_PACKAGE)

# ===== Perbaikan: hasil galeri diteruskan dari MainTabsActivity =====
edit(J + "ui/MainTabsActivity.java", "    @Override\n    public void onResume() {\n        super.onResume();\n        blur3_updateColors();",
     """    @Override
    public void onActivityResultFragment(int requestCode, int resultCode, android.content.Intent data) {
        if (requestCode == 7741 && dialogsActivity != null) {
            dialogsActivity.onActivityResultFragment(requestCode, resultCode, data);
            return;
        }
        super.onActivityResultFragment(requestCode, resultCode, data);
    }

    @Override
    public void onResume() {
        super.onResume();
        blur3_updateColors();""")
edit(D, "if (resultCode == Activity.RESULT_OK && data != null && data.getData() != null && TemyUI.saveBackground(data.getData())) {\n                temyRefresh();\n            }",
     """if (resultCode == Activity.RESULT_OK && data != null && data.getData() != null) {
                boolean saved = TemyUI.saveBackground(data.getData());
                if (saved) temyRefresh();
                android.widget.Toast.makeText(getParentActivity(), saved ? "Background dipasang" : "Gagal membaca gambar", android.widget.Toast.LENGTH_SHORT).show();
            }""")

# judul layar chat: teks Temygram, bukan logo Telegram
edit(D, "                ssb.setSpan(new ImageSpan(logoDrawable), 0, ssb.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);\n", "")
print("Perbaikan background dan judul sukses")

# ===== Perbaikan: layar blur nyangkut setelah Haptic Peek =====
# swipe tutup hanya dari bagian atas, supaya scroll isi preview tidak ikut menutup
edit(A, "temyDownY = ev.getRawY();", "temyDownY = ev.getRawY() < org.telegram.messenger.AndroidUtilities.displaySize.y * 0.2f ? ev.getRawY() : -1;")
# pengaman: buang lapisan blur kalau preview sudah tidak ada
edit(D, "        blurredView.setVisibility(View.VISIBLE);\n        checkUi_mainTabsVisible();\n    }\n",
        """        blurredView.setVisibility(View.VISIBLE);
        checkUi_mainTabsVisible();
        AndroidUtilities.runOnUIThread(this::temyCheckBlur, 700);
    }

    private void temyCheckBlur() {
        if (blurredView == null || blurredView.getVisibility() != View.VISIBLE) {
            return;
        }
        if (parentLayout != null && parentLayout.isInPreviewMode()) {
            AndroidUtilities.runOnUIThread(this::temyCheckBlur, 400);
            return;
        }
        blurredView.setVisibility(View.GONE);
        blurredView.setBackground(null);
        checkUi_mainTabsVisible();
    }
""")

# background di layar kontak
C2 = J + "ui/ContactsActivity.java"
edit(C2, "    public void onResume() {\n        super.onResume();\n",
         "    public void onResume() {\n        super.onResume();\n        TemyUI.applyBackground(fragmentView);\n")
print("Perbaikan blur dan background kontak sukses")

# ===== Chat langsung via ID =====
edit(D, '            io.add(R.drawable.msg_archive, "Arsipkan semua chat", this::temyArchiveAll);\n',
        '            io.add(R.drawable.msg_archive, "Arsipkan semua chat", this::temyArchiveAll);\n            io.add(R.drawable.msg_openprofile, "Chat via ID", this::temyChatById);\n')
edit(D, "    private void temyArchiveAll() {\n", """    private void temyChatById() {
        final android.widget.EditText input = new android.widget.EditText(getParentActivity());
        input.setHint("contoh: 123456789 atau -1001234567890");
        input.setInputType(android.text.InputType.TYPE_CLASS_NUMBER | android.text.InputType.TYPE_NUMBER_FLAG_SIGNED);
        input.setTextColor(getThemedColor(Theme.key_dialogTextBlack));
        input.setHintTextColor(getThemedColor(Theme.key_dialogTextHint));
        new org.telegram.ui.ActionBar.AlertDialog.Builder(getParentActivity())
                .setTitle("Chat via ID")
                .setView(input)
                .setPositiveButton("Buka", (d, w) -> temyOpenId(input.getText().toString().trim()))
                .setNegativeButton("Batal", null)
                .show();
    }

    private void temyOpenId(String text) {
        final long id;
        try {
            id = Long.parseLong(text);
        } catch (Exception e) {
            android.widget.Toast.makeText(getParentActivity(), "ID tidak valid", android.widget.Toast.LENGTH_SHORT).show();
            return;
        }
        final long chatId = id < -1000000000000L ? -id - 1000000000000L : -id;
        getMessagesStorage().getStorageQueue().postRunnable(() -> {
            final TLRPC.User user = id > 0 ? getMessagesStorage().getUser(id) : null;
            final TLRPC.Chat chat = id < 0 ? getMessagesStorage().getChat(chatId) : null;
            AndroidUtilities.runOnUIThread(() -> {
                if (getParentActivity() == null) {
                    return;
                }
                Bundle args = new Bundle();
                if (id > 0 && (getMessagesController().getUser(id) != null || user != null)) {
                    if (getMessagesController().getUser(id) == null) getMessagesController().putUser(user, true);
                    args.putLong("user_id", id);
                } else if (id < 0 && (getMessagesController().getChat(chatId) != null || chat != null)) {
                    if (getMessagesController().getChat(chatId) == null) getMessagesController().putChat(chat, true);
                    args.putLong("chat_id", chatId);
                } else {
                    android.widget.Toast.makeText(getParentActivity(), "ID belum dikenal akun ini. Harus pernah ketemu di chat, grup, atau kontak.", android.widget.Toast.LENGTH_LONG).show();
                    return;
                }
                if (getMessagesController().checkCanOpenChat(args, this)) {
                    presentFragment(new ChatActivity(args));
                }
            });
        });
    }

    private void temyArchiveAll() {
""")
print("Chat via ID sukses")

# ===== Balas otomatis (chat pribadi saja) =====
N = J + "messenger/NotificationsController.java"
edit(N, "    public void processNewMessages(ArrayList<MessageObject> messageObjects, boolean isLast, boolean isFcm, CountDownLatch countDownLatch) {\n",
        """    private void temyAutoReply(ArrayList<MessageObject> messages) {
        final SharedPreferences prefs = org.telegram.messenger.ApplicationLoader.applicationContext.getSharedPreferences("temy", Context.MODE_PRIVATE);
        if (messages == null || !prefs.getBoolean("auto_on" + currentAccount, false)) {
            return;
        }
        final String text = prefs.getString("auto_text" + currentAccount, "");
        final ArrayList<MessageObject> copy = new ArrayList<>(messages);
        org.telegram.messenger.AndroidUtilities.runOnUIThread(() -> {
            for (MessageObject message : copy) {
                if (message == null || message.messageOwner == null || message.isOut() || message.messageOwner.action != null) {
                    continue;
                }
                long did = message.getDialogId();
                if (did <= 0 || did == 777000 || did == getUserConfig().getClientUserId()) {
                    continue;
                }
                TLRPC.User user = getMessagesController().getUser(did);
                if (user == null || user.bot || user.support || text.isEmpty()) {
                    continue;
                }
                // hanya pesan baru, dan maksimal sekali per orang tiap 1 jam
                long now = System.currentTimeMillis();
                if (getConnectionsManager().getCurrentTime() - message.messageOwner.date > 120) {
                    continue;
                }
                String key = "auto_last" + currentAccount + "_" + did;
                if (now - prefs.getLong(key, 0) < 3600000L) {
                    continue;
                }
                prefs.edit().putLong(key, now).apply();
                getSendMessagesHelper().sendMessage(SendMessagesHelper.SendMessageParams.of(text, did));
            }
        });
    }

    public void processNewMessages(ArrayList<MessageObject> messageObjects, boolean isLast, boolean isFcm, CountDownLatch countDownLatch) {
        temyAutoReply(messageObjects);
""")

edit(D, '            io.add(R.drawable.msg_openprofile, "Chat via ID", this::temyChatById);\n',
        '            io.add(R.drawable.msg_openprofile, "Chat via ID", this::temyChatById);\n            io.add(R.drawable.msg_customize, "Balas otomatis", this::temyAutoReplySettings);\n')
edit(D, "    private void temyChatById() {\n", """    private void temyAutoReplySettings() {
        final android.content.SharedPreferences prefs = getParentActivity().getSharedPreferences("temy", Activity.MODE_PRIVATE);
        final boolean on = prefs.getBoolean("auto_on" + currentAccount, false);
        final android.widget.EditText input = new android.widget.EditText(getParentActivity());
        input.setText(prefs.getString("auto_text" + currentAccount, "Maaf, lagi sibuk. Nanti gw balas ya."));
        input.setTextColor(getThemedColor(Theme.key_dialogTextBlack));
        new org.telegram.ui.ActionBar.AlertDialog.Builder(getParentActivity())
                .setTitle("Balas otomatis: " + (on ? "ON" : "OFF"))
                .setView(input)
                .setPositiveButton("Aktifkan", (d, w) -> prefs.edit()
                        .putString("auto_text" + currentAccount, input.getText().toString().trim())
                        .putBoolean("auto_on" + currentAccount, true).apply())
                .setNegativeButton("Matikan", (d, w) -> prefs.edit().putBoolean("auto_on" + currentAccount, false).apply())
                .show();
    }

    private void temyChatById() {
""")
print("Balas otomatis sukses")

# ===== Haptic Peek lebih smooth (gaya iOS) =====
edit(A, "float duration = preview && open ? 190.0f : 150.0f;", "float duration = preview && open ? 320.0f : 180.0f;")
edit(A, """                        containerView.setScaleX(0.7f + 0.3f * interpolated);
                        containerView.setScaleY(0.7f + 0.3f * interpolated);
                        if (previewMenu != null) {""", """                        containerView.setScaleX(0.55f + 0.45f * interpolated);
                        containerView.setScaleY(0.55f + 0.45f * interpolated);
                        if (previewMenu != null) {""")
edit(A, "previewBackgroundDrawable.setAlpha((int) (0x2e * clampedInterpolated));", "previewBackgroundDrawable.setAlpha((int) (0x55 * clampedInterpolated));")
edit(A, "boundsWithPaddingRoundRect(0, dp(menu == null ? 24 : 12))", "boundsWithPaddingRoundRect(0, dp(menu == null ? 34 : 30))")
edit(D, "cell.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS,", "cell.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP,")

# ===== Konfeti saat menyalin ID =====
edit(P, """                AndroidUtilities.addToClipboard(getProfileIdText());
""", """                AndroidUtilities.addToClipboard(getProfileIdText());
                if (getParentActivity() instanceof LaunchActivity && ((LaunchActivity) getParentActivity()).getFireworksOverlay() != null) {
                    ((LaunchActivity) getParentActivity()).getFireworksOverlay().start();
                }
""")

# ===== Teks gaya: .tebal .lebar .balik .alay =====
E = J + "ui/Components/ChatActivityEnterView.java"
edit(E, "    public boolean processSendingText(CharSequence text, boolean notify, int scheduleDate, int scheduleRepeatPeriod, long payStars) {\n",
        r'''    private static CharSequence temyStyle(CharSequence input) {
        if (input == null) return null;
        String s = input.toString();
        int space = s.indexOf(' ');
        if (space < 0) return input;
        String cmd = s.substring(0, space);
        if (!cmd.equals(".tebal") && !cmd.equals(".lebar") && !cmd.equals(".balik") && !cmd.equals(".alay")) return input;
        String body = s.substring(space + 1);
        final String flipped = "ɐqɔpǝɟƃɥᴉɾʞlɯuodbɹsʇnʌʍxʎz";
        StringBuilder out = new StringBuilder();
        int letter = 0;
        for (int i = 0; i < body.length(); i++) {
            char c = body.charAt(i);
            if (cmd.equals(".tebal")) {
                if (c >= 'A' && c <= 'Z') out.appendCodePoint(0x1D5D4 + c - 'A');
                else if (c >= 'a' && c <= 'z') out.appendCodePoint(0x1D5EE + c - 'a');
                else if (c >= '0' && c <= '9') out.appendCodePoint(0x1D7EC + c - '0');
                else out.append(c);
            } else if (cmd.equals(".lebar")) {
                if (c == ' ') out.append('　');
                else if (c > ' ' && c <= '~') out.append((char) (c + 0xFEE0));
                else out.append(c);
            } else if (cmd.equals(".balik")) {
                char low = Character.toLowerCase(c);
                out.insert(0, low >= 'a' && low <= 'z' ? flipped.charAt(low - 'a') : c);
            } else {
                int at = "aiueo".indexOf(Character.toLowerCase(c));
                if (at == 0) out.append('4');
                else if (at == 1) out.append('1');
                else if (at == 4) out.append('0');
                else out.append(letter++ % 2 == 0 ? Character.toUpperCase(c) : Character.toLowerCase(c));
            }
        }
        // emoji di mode balik akan rusak, jadi kirim apa adanya
        if (cmd.equals(".balik") && body.codePointCount(0, body.length()) != body.length()) return body;
        return out.toString();
    }

    public boolean processSendingText(CharSequence text, boolean notify, int scheduleDate, int scheduleRepeatPeriod, long payStars) {
        return temySendText(temyStyle(text), notify, scheduleDate, scheduleRepeatPeriod, payStars);
    }

    private boolean temySendText(CharSequence text, boolean notify, int scheduleDate, int scheduleRepeatPeriod, long payStars) {
''')
print("Smooth, konfeti, teks gaya sukses")

# ===== Judul atas "Temygram" (layar utama pakai gambar logo, bukan teks) =====
S_CELL = J + "ui/Stories/DialogStoriesCell.java"
edit(S_CELL, "        telegramLogoView.setImageResource(R.drawable.telegram_logo_2);\n",
     "        telegramLogoView.setImageDrawable(org.telegram.ui.TemyUI.titleLogo());\n")
edit(S_CELL, "addView(telegramLogoView, LayoutHelper.createFrame(90, 22));", "addView(telegramLogoView, LayoutHelper.createFrame(132, 24));")
edit(S_CELL, "telegramLogoView.setContentDescription(getString(R.string.AppName));", 'telegramLogoView.setContentDescription("Temygram");')
# nama jangan ketimpa paket bahasa dari server
edit(D, "SpannableStringBuilder ssb = new SpannableStringBuilder(getString(R.string.AppName));", 'SpannableStringBuilder ssb = new SpannableStringBuilder("Temygram");')
print("Judul Temygram sukses")

# ===== Ikon aplikasi di samping judul =====
edit(J + "ui/TemyUI.java", "    // Tebakan kasar dari urutan ID, bukan data resmi\n", """    private static Bitmap appIcon() {
        return BitmapFactory.decodeResource(ApplicationLoader.applicationContext.getResources(), org.telegram.messenger.R.mipmap.temy_fg);
    }

    private static void drawIcon(Canvas canvas, Bitmap icon, float left, float top, float size) {
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
        BitmapShader shader = new BitmapShader(icon, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP);
        Matrix m = new Matrix();
        // ambil bagian tengah gambar supaya wajahnya penuh di lingkaran
        float s = size * 1.35f / icon.getWidth();
        m.setScale(s, s);
        m.postTranslate(left - size * 0.175f, top - size * 0.175f);
        shader.setLocalMatrix(m);
        p.setShader(shader);
        canvas.drawCircle(left + size / 2, top + size / 2, size / 2, p);
    }

    // ikon kecil untuk judul berbentuk teks
    public static Drawable smallIcon() {
        int size = org.telegram.messenger.AndroidUtilities.dp(24);
        Bitmap out = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888);
        drawIcon(new Canvas(out), appIcon(), 0, 0, size);
        Drawable d = new android.graphics.drawable.BitmapDrawable(ApplicationLoader.applicationContext.getResources(), out);
        d.setBounds(0, 0, size, size);
        return d;
    }

    // ikon + tulisan Temygram untuk layar utama; warna tema hanya mengenai tulisan
    public static Drawable titleLogo() {
        final Bitmap icon = appIcon();
        final int width = org.telegram.messenger.AndroidUtilities.dp(132);
        final int height = org.telegram.messenger.AndroidUtilities.dp(24);
        final Paint text = new Paint(Paint.ANTI_ALIAS_FLAG);
        text.setColor(0xffffffff);
        text.setTypeface(org.telegram.messenger.AndroidUtilities.bold());
        text.setTextSize(org.telegram.messenger.AndroidUtilities.dp(20));
        final float room = width - height - org.telegram.messenger.AndroidUtilities.dp(7);
        if (text.measureText("Temygram") > room) {
            text.setTextSize(text.getTextSize() * room / text.measureText("Temygram"));
        }
        return new Drawable() {
            @Override
            public void draw(Canvas canvas) {
                Rect b = getBounds();
                drawIcon(canvas, icon, b.left, b.top, height);
                canvas.drawText("Temygram", b.left + height + org.telegram.messenger.AndroidUtilities.dp(7), b.top + height * 0.78f, text);
            }

            @Override
            public int getIntrinsicWidth() {
                return width;
            }

            @Override
            public int getIntrinsicHeight() {
                return height;
            }

            @Override
            public void setAlpha(int alpha) {
                text.setAlpha(alpha);
            }

            @Override
            public void setColorFilter(ColorFilter filter) {
                text.setColorFilter(filter);
                invalidateSelf();
            }

            @Override
            public int getOpacity() {
                return PixelFormat.TRANSLUCENT;
            }
        };
    }

    // Tebakan kasar dari urutan ID, bukan data resmi
""")
edit(D, 'SpannableStringBuilder ssb = new SpannableStringBuilder("Temygram");\n',
     'SpannableStringBuilder ssb = new SpannableStringBuilder("  Temygram");\n                ssb.setSpan(new ImageSpan(TemyUI.smallIcon()), 0, 1, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);\n')
print("Ikon judul sukses")

# ===== Alat Temygram: pantau identitas, kalkulator, QRIS, kunci chat, sensor, baca semua, cache =====
(root / (J + "ui/TemyQris.java")).write_text("""package org.telegram.ui;

// Ubah payload QRIS statis jadi bernominal (format EMV: tag 2 digit, panjang 2 digit, isi)
public class TemyQris {
    public static String crc(String s) {
        int c = 0xFFFF;
        for (byte b : s.getBytes(java.nio.charset.StandardCharsets.UTF_8)) {
            c ^= (b & 0xFF) << 8;
            for (int i = 0; i < 8; i++) c = (c & 0x8000) != 0 ? (c << 1) ^ 0x1021 : c << 1;
            c &= 0xFFFF;
        }
        return String.format(java.util.Locale.US, "%04X", c);
    }

    private static java.util.LinkedHashMap<String, String> parse(String s) {
        java.util.LinkedHashMap<String, String> map = new java.util.LinkedHashMap<>();
        int i = 0;
        while (i < s.length()) {
            String tag = s.substring(i, i + 2);
            int len = Integer.parseInt(s.substring(i + 2, i + 4));
            map.put(tag, s.substring(i + 4, i + 4 + len));
            i += 4 + len;
        }
        return map;
    }

    public static boolean valid(String s) {
        try {
            int n = s.length();
            return s.startsWith("000201") && s.substring(n - 8, n - 4).equals("6304")
                    && crc(s.substring(0, n - 4)).equalsIgnoreCase(s.substring(n - 4)) && parse(s).containsKey("58");
        } catch (Exception e) {
            return false;
        }
    }

    public static String merchant(String s) {
        String name = parse(s).get("59");
        return name == null ? "-" : name;
    }

    private static String field(String tag, String value) {
        return tag + String.format(java.util.Locale.US, "%02d", value.length()) + value;
    }

    public static String withAmount(String s, long amount) {
        java.util.LinkedHashMap<String, String> map = parse(s);
        map.put("01", "12");
        for (String tag : new String[]{"54", "55", "56", "57", "63"}) map.remove(tag);
        StringBuilder out = new StringBuilder();
        for (java.util.Map.Entry<String, String> e : map.entrySet()) {
            if (e.getKey().equals("58")) out.append(field("54", String.valueOf(amount)));
            out.append(field(e.getKey(), e.getValue()));
        }
        out.append("6304");
        return out + crc(out.toString());
    }
}
""", encoding="utf-8")

(root / (J + "ui/TemyTools.java")).write_text("""package org.telegram.ui;

import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.net.Uri;
import android.provider.MediaStore;
import android.text.InputType;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.Toast;

import androidx.annotation.NonNull;
import androidx.biometric.BiometricPrompt;
import androidx.core.content.ContextCompat;

import com.google.zxing.BarcodeFormat;
import com.google.zxing.BinaryBitmap;
import com.google.zxing.DecodeHintType;
import com.google.zxing.EncodeHintType;
import com.google.zxing.MultiFormatReader;
import com.google.zxing.RGBLuminanceSource;
import com.google.zxing.common.BitMatrix;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeWriter;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.UserObject;
import org.telegram.tgnet.TLRPC;
import org.telegram.ui.ActionBar.AlertDialog;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.Theme;

public class TemyTools {
    public static final int PICK_QRIS = 7742;

    private static SharedPreferences prefs() {
        return ApplicationLoader.applicationContext.getSharedPreferences("temy", Context.MODE_PRIVATE);
    }

    private static void toast(String text) {
        Toast.makeText(ApplicationLoader.applicationContext, text, Toast.LENGTH_LONG).show();
    }

    private static EditText input(BaseFragment f, String hint, boolean number) {
        EditText e = new EditText(f.getParentActivity());
        e.setHint(hint);
        if (number) e.setInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        e.setTextColor(Theme.getColor(Theme.key_dialogTextBlack));
        e.setHintTextColor(Theme.getColor(Theme.key_dialogTextHint));
        return e;
    }

    private static LinearLayout column(BaseFragment f, android.view.View... views) {
        LinearLayout l = new LinearLayout(f.getParentActivity());
        l.setOrientation(LinearLayout.VERTICAL);
        l.setPadding(AndroidUtilities.dp(22), 0, AndroidUtilities.dp(22), 0);
        for (android.view.View v : views) l.addView(v);
        return l;
    }

    public static void menu(BaseFragment f) {
        boolean censor = prefs().getBoolean("censor", false);
        CharSequence[] items = {"Kalkulator fee rekber", "QRIS dinamis", "Tandai semua dibaca", "Bersihkan cache",
                censor ? "Sensor email dan nomor: ON" : "Sensor email dan nomor: OFF"};
        new AlertDialog.Builder(f.getParentActivity()).setTitle("Alat Temygram").setItems(items, (d, which) -> {
            if (which == 0) fee(f);
            else if (which == 1) qris(f);
            else if (which == 2) {
                f.getMessagesStorage().readAllDialogs(-1);
                toast("Semua chat ditandai dibaca");
            } else if (which == 3) {
                f.presentFragment(new CacheControlActivity());
            } else {
                prefs().edit().putBoolean("censor", !censor).apply();
                toast(censor ? "Sensor mati" : "Sensor aktif, geser daftar chat untuk memperbarui");
            }
        }).show();
    }

    private static String rupiah(long v) {
        return "Rp" + String.format(java.util.Locale.US, "%,d", v).replace(',', '.');
    }

    private static void fee(BaseFragment f) {
        EditText amount = input(f, "Nominal transaksi", true);
        EditText percent = input(f, "Fee persen (contoh 2.5)", true);
        EditText flat = input(f, "Fee tetap (Rp)", true);
        percent.setText(prefs().getString("fee_percent", ""));
        flat.setText(prefs().getString("fee_flat", ""));
        new AlertDialog.Builder(f.getParentActivity()).setTitle("Kalkulator fee rekber").setView(column(f, amount, percent, flat))
                .setPositiveButton("Salin hasil", (d, w) -> {
                    try {
                        long a = Long.parseLong(amount.getText().toString().trim());
                        String p = percent.getText().toString().trim(), x = flat.getText().toString().trim();
                        long fee = Math.round(a * (p.isEmpty() ? 0 : Double.parseDouble(p)) / 100) + (x.isEmpty() ? 0 : Long.parseLong(x));
                        prefs().edit().putString("fee_percent", p).putString("fee_flat", x).apply();
                        String text = "Nominal: " + rupiah(a) + "\\nFee rekber: " + rupiah(fee) + "\\nTotal transfer: " + rupiah(a + fee);
                        AndroidUtilities.addToClipboard(text);
                        toast(text);
                    } catch (Exception e) {
                        toast("Angka tidak valid");
                    }
                }).setNegativeButton("Batal", null).show();
    }

    private static void pickQris(BaseFragment f) {
        Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
        intent.setType("image/*");
        f.startActivityForResult(intent, PICK_QRIS);
    }

    public static void qris(BaseFragment f) {
        String saved = prefs().getString("qris", null);
        if (saved == null) {
            pickQris(f);
            return;
        }
        EditText amount = input(f, "Nominal (Rp)", false);
        amount.setInputType(InputType.TYPE_CLASS_NUMBER);
        new AlertDialog.Builder(f.getParentActivity()).setTitle("QRIS: " + TemyQris.merchant(saved)).setView(column(f, amount))
                .setPositiveButton("Buat QR", (d, w) -> {
                    try {
                        long a = Long.parseLong(amount.getText().toString().trim());
                        if (a <= 0) throw new IllegalArgumentException();
                        showQr(f, TemyQris.merchant(saved), a, TemyQris.withAmount(saved, a));
                    } catch (Exception e) {
                        toast("Nominal tidak valid");
                    }
                })
                .setNeutralButton("Ganti QRIS", (d, w) -> pickQris(f))
                .setNegativeButton("Batal", null).show();
    }

    private static void showQr(BaseFragment f, String name, long amount, String payload) throws Exception {
        java.util.Map<EncodeHintType, Object> hints = new java.util.HashMap<>();
        hints.put(EncodeHintType.MARGIN, 2);
        BitMatrix m = new QRCodeWriter().encode(payload, BarcodeFormat.QR_CODE, 800, 800, hints);
        Bitmap bmp = Bitmap.createBitmap(800, 920, Bitmap.Config.ARGB_8888);
        bmp.eraseColor(Color.WHITE);
        for (int x = 0; x < 800; x++) {
            for (int y = 0; y < 800; y++) {
                if (m.get(x, y)) bmp.setPixel(x, y, Color.BLACK);
            }
        }
        Canvas canvas = new Canvas(bmp);
        Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        paint.setColor(Color.BLACK);
        paint.setTextAlign(Paint.Align.CENTER);
        paint.setTextSize(38);
        canvas.drawText(name, 400, 840, paint);
        paint.setTextSize(48);
        canvas.drawText(rupiah(amount), 400, 900, paint);
        ImageView image = new ImageView(f.getParentActivity());
        image.setImageBitmap(bmp);
        image.setAdjustViewBounds(true);
        new AlertDialog.Builder(f.getParentActivity()).setView(column(f, image))
                .setPositiveButton("Simpan ke galeri", (d, w) -> {
                    try {
                        String url = MediaStore.Images.Media.insertImage(f.getParentActivity().getContentResolver(), bmp, "QRIS " + amount, "Temygram");
                        toast(url != null ? "Tersimpan di galeri" : "Gagal menyimpan");
                    } catch (Exception e) {
                        toast("Gagal menyimpan, cek izin penyimpanan");
                    }
                })
                .setNegativeButton("Tutup", null).show();
    }

    public static void onQrisPicked(BaseFragment f, Uri uri) {
        try (java.io.InputStream in = ApplicationLoader.applicationContext.getContentResolver().openInputStream(uri)) {
            Bitmap bmp = BitmapFactory.decodeStream(in);
            float scale = Math.min(1f, 1600f / Math.max(bmp.getWidth(), bmp.getHeight()));
            bmp = Bitmap.createScaledBitmap(bmp, Math.round(bmp.getWidth() * scale), Math.round(bmp.getHeight() * scale), true);
            int w = bmp.getWidth(), h = bmp.getHeight();
            int[] pixels = new int[w * h];
            bmp.getPixels(pixels, 0, w, 0, 0, w, h);
            java.util.Map<DecodeHintType, Object> hints = new java.util.HashMap<>();
            hints.put(DecodeHintType.TRY_HARDER, Boolean.TRUE);
            String text = new MultiFormatReader().decode(new BinaryBitmap(new HybridBinarizer(new RGBLuminanceSource(w, h, pixels))), hints).getText();
            if (!TemyQris.valid(text)) {
                toast("Itu bukan QRIS yang valid");
                return;
            }
            prefs().edit().putString("qris", text).apply();
            qris(f);
        } catch (Exception e) {
            toast("QR tidak terbaca, pakai gambar yang lebih jelas");
        }
    }

    // ---- sensor daftar chat ----
    public static CharSequence censor(CharSequence text) {
        if (text == null || !prefs().getBoolean("censor", false)) return text;
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("[^\\\\s@]+@[^\\\\s]+|(\\\\+62|\\\\b08)[0-9 -]{7,}[0-9]").matcher(text);
        android.text.SpannableStringBuilder out = null;
        int shift = 0;
        while (m.find()) {
            if (out == null) out = new android.text.SpannableStringBuilder(text);
            out.replace(m.start() + shift, m.end() + shift, "[disensor]");
            shift += 10 - (m.end() - m.start());
        }
        return out == null ? text : out;
    }

    // ---- kunci chat ----
    public static boolean isLocked(int account, long dialogId) {
        return prefs().getBoolean("lock" + account + "_" + dialogId, false);
    }

    public static void authenticate(Runnable success, Runnable fail) {
        try {
            BiometricPrompt prompt = new BiometricPrompt(LaunchActivity.instance, ContextCompat.getMainExecutor(ApplicationLoader.applicationContext), new BiometricPrompt.AuthenticationCallback() {
                @Override
                public void onAuthenticationSucceeded(@NonNull BiometricPrompt.AuthenticationResult result) {
                    success.run();
                }

                @Override
                public void onAuthenticationError(int code, @NonNull CharSequence message) {
                    toast(message.toString());
                    fail.run();
                }
            });
            prompt.authenticate(new BiometricPrompt.PromptInfo.Builder().setTitle("Chat terkunci").setDeviceCredentialAllowed(true).build());
        } catch (Exception e) {
            toast("Aktifkan kunci layar atau sidik jari di HP");
            fail.run();
        }
    }

    // ---- pantau nama dan username ----
    private static String identity(TLRPC.User user) {
        String username = UserObject.getPublicUsername(user);
        return UserObject.getUserName(user) + (username == null ? " (tanpa username)" : " (@" + username + ")");
    }

    public static void profileMenu(BaseFragment f, int account, long dialogId, String fullInfo) {
        boolean locked = isLocked(account, dialogId);
        String watchKey = "watch" + account + "_" + dialogId;
        boolean watched = prefs().contains(watchKey);
        java.util.ArrayList<CharSequence> items = new java.util.ArrayList<>();
        items.add("Salin info lengkap");
        items.add(locked ? "Buka kunci chat ini" : "Kunci chat ini");
        if (dialogId > 0) items.add(watched ? "Berhenti pantau nama" : "Pantau nama dan username");
        new AlertDialog.Builder(f.getParentActivity()).setItems(items.toArray(new CharSequence[0]), (d, which) -> {
            if (which == 0) {
                AndroidUtilities.addToClipboard(fullInfo);
                toast("Info disalin");
            } else if (which == 1) {
                authenticate(() -> {
                    prefs().edit().putBoolean("lock" + account + "_" + dialogId, !locked).apply();
                    toast(locked ? "Kunci dibuka" : "Chat dikunci");
                }, () -> {});
            } else if (watched) {
                prefs().edit().remove(watchKey).apply();
                toast("Tidak dipantau lagi");
            } else {
                TLRPC.User user = f.getMessagesController().getUser(dialogId);
                if (user != null) {
                    prefs().edit().putString(watchKey, identity(user)).apply();
                    toast("Dipantau");
                }
            }
        }).show();
    }

    public static void checkWatched(BaseFragment f, int account) {
        if (f.getParentActivity() == null) return;
        String prefix = "watch" + account + "_";
        StringBuilder changes = new StringBuilder();
        for (java.util.Map.Entry<String, ?> entry : prefs().getAll().entrySet()) {
            if (!entry.getKey().startsWith(prefix)) continue;
            long id = Long.parseLong(entry.getKey().substring(prefix.length()));
            TLRPC.User user = f.getMessagesController().getUser(id);
            if (user == null || user.min) continue;
            String now = identity(user);
            if (!now.equals(entry.getValue())) {
                changes.append("ID ").append(id).append("\\nDulu: ").append(entry.getValue()).append("\\nSekarang: ").append(now).append("\\n\\n");
                prefs().edit().putString(entry.getKey(), now).apply();
            }
        }
        if (changes.length() > 0) {
            new AlertDialog.Builder(f.getParentActivity()).setTitle("Identitas berubah").setMessage(changes.toString().trim())
                    .setPositiveButton("OK", null).show();
        }
    }
}
""", encoding="utf-8")

# menu utama
edit(D, '            io.add(R.drawable.msg_openprofile, "Chat via ID", this::temyChatById);\n',
        '            io.add(R.drawable.msg_openprofile, "Chat via ID", this::temyChatById);\n            io.add(R.drawable.msg_customize, "Alat Temygram", () -> TemyTools.menu(this));\n')
edit(D, "        if (requestCode == 7741) {\n", """        if (requestCode == TemyTools.PICK_QRIS) {
            if (resultCode == Activity.RESULT_OK && data != null && data.getData() != null) {
                TemyTools.onQrisPicked(this, data.getData());
            }
            return;
        }
        if (requestCode == 7741) {
""")
edit(J + "ui/MainTabsActivity.java", "if (requestCode == 7741 && dialogsActivity != null) {",
     "if ((requestCode == 7741 || requestCode == TemyTools.PICK_QRIS) && dialogsActivity != null) {")
edit(D, "        temyRefresh();\n    }\n" if False else "    private void temyRefresh() {\n", "    private void temyRefresh() {\n        TemyTools.checkWatched(this, currentAccount);\n")

# tahan baris ID = menu
edit(P, """            AndroidUtilities.addToClipboard(getProfileFullInfo());
            android.widget.Toast.makeText(getParentActivity(), "Info disalin", android.widget.Toast.LENGTH_SHORT).show();
""", """            TemyTools.profileMenu(this, currentAccount, userId != 0 ? userId : -chatId, getProfileFullInfo());
""")

# gerbang kunci di layar chat; preview dimatikan untuk chat terkunci
edit(C, "    public void onResume() {\n        super.onResume();\n        checkShowBlur(false);\n",
        """    public void onResume() {
        super.onResume();
        if (!temyUnlocked && fragmentView != null && TemyTools.isLocked(currentAccount, dialog_id)) {
            fragmentView.setVisibility(View.INVISIBLE);
            if (!temyAsking) {
                temyAsking = true;
                TemyTools.authenticate(() -> {
                    temyUnlocked = true;
                    temyAsking = false;
                    fragmentView.setVisibility(View.VISIBLE);
                }, () -> {
                    temyAsking = false;
                    finishFragment();
                });
            }
        }
        checkShowBlur(false);
""")
edit(C, "    private boolean temyHideSender;\n", "    private boolean temyHideSender;\n    private boolean temyUnlocked;\n    private boolean temyAsking;\n")
edit(D, "    public boolean showChatPreview(DialogCell cell) {\n",
        """    public boolean showChatPreview(DialogCell cell) {
        if (TemyTools.isLocked(currentAccount, cell.getDialogId())) {
            return false;
        }
""")

# sensor di daftar chat
edit(J + "ui/Cells/DialogCell.java", "            Layout.Alignment align = isForum && LocaleController.isRTL ? Layout.Alignment.ALIGN_OPPOSITE : Layout.Alignment.ALIGN_NORMAL;\n            if ((useForceThreeLines || SharedConfig.useThreeLinesLayout) && !hasTags()) {\n                if (thumbsCount > 0 && messageNameString != null) {",
     "            messageStringFinal = org.telegram.ui.TemyTools.censor(messageStringFinal);\n            Layout.Alignment align = isForum && LocaleController.isRTL ? Layout.Alignment.ALIGN_OPPOSITE : Layout.Alignment.ALIGN_NORMAL;\n            if ((useForceThreeLines || SharedConfig.useThreeLinesLayout) && !hasTags()) {\n                if (thumbsCount > 0 && messageNameString != null) {")
print("Alat Temygram sukses")

# ===== Keluar group massal dan kunci aplikasi =====
T = J + "ui/TemyTools.java"
L = J + "ui/LaunchActivity.java"

edit(T, r'''        CharSequence[] items = {"Kalkulator fee rekber", "QRIS dinamis", "Tandai semua dibaca", "Bersihkan cache",
                censor ? "Sensor email dan nomor: ON" : "Sensor email dan nomor: OFF"};
''', r'''        CharSequence[] items = {"Kalkulator fee rekber", "QRIS dinamis", "Tandai semua dibaca", "Bersihkan cache",
                censor ? "Sensor email dan nomor: ON" : "Sensor email dan nomor: OFF",
                leaving ? "Stop keluar group massal" : "Keluar group massal",
                appLockEnabled() ? "Kunci aplikasi: ON" : "Kunci aplikasi: OFF"};
''')
edit(T, r'''            } else {
                prefs().edit().putBoolean("censor", !censor).apply();
                toast(censor ? "Sensor mati" : "Sensor aktif, geser daftar chat untuk memperbarui");
            }
''', r'''            } else if (which == 4) {
                prefs().edit().putBoolean("censor", !censor).apply();
                toast(censor ? "Sensor mati" : "Sensor aktif, geser daftar chat untuk memperbarui");
            } else if (which == 5) {
                if (leaving) {
                    leaving = false;
                    toast("Dihentikan");
                } else {
                    pickGroups(f);
                }
            } else {
                toggleAppLock(f);
            }
''')

edit(T, r'''    public static void authenticate(Runnable success, Runnable fail) {
        try {''', r'''    public static void authenticate(Runnable success, Runnable fail) {
        authenticate("Chat terkunci", success, fail);
    }

    private static void authenticate(String title, Runnable success, Runnable fail) {
        try {''')
edit(T, 'setTitle("Chat terkunci").setDeviceCredentialAllowed(true)', 'setTitle(title).setDeviceCredentialAllowed(true)')

edit(T, r'''    // ---- pantau nama dan username ----''', r'''    // ---- keluar group massal ----
    private static boolean leaving;

    private static android.app.AlertDialog.Builder systemDialog(Context context) {
        return new android.app.AlertDialog.Builder(context, Theme.isCurrentThemeDark()
                ? android.R.style.Theme_DeviceDefault_Dialog_Alert
                : android.R.style.Theme_DeviceDefault_Light_Dialog_Alert);
    }

    private static void pickGroups(BaseFragment f) {
        java.util.ArrayList<Long> ids = new java.util.ArrayList<>();
        java.util.ArrayList<String> labels = new java.util.ArrayList<>();
        java.util.ArrayList<Boolean> picked = new java.util.ArrayList<>();
        for (TLRPC.Dialog dialog : new java.util.ArrayList<>(f.getMessagesController().getAllDialogs())) {
            if (!org.telegram.messenger.DialogObject.isChatDialog(dialog.id)) continue;
            TLRPC.Chat chat = f.getMessagesController().getChat(-dialog.id);
            if (chat == null || org.telegram.messenger.ChatObject.isNotInChat(chat)
                    || org.telegram.messenger.ChatObject.isChannelAndNotMegaGroup(chat)
                    || org.telegram.messenger.ChatObject.isMonoForum(chat)
                    || org.telegram.messenger.ChatObject.isCommunity(chat)) continue;
            boolean admin = org.telegram.messenger.ChatObject.hasAdminRights(chat);
            ids.add(chat.id);
            labels.add(chat.title + (chat.creator ? " (pemilik)" : admin ? " (admin)" : "") + (dialog.pinned ? " (pin)" : ""));
            // group milik sendiri, tempat jadi admin, dan yang di-pin tidak dicentang otomatis
            picked.add(!admin && !dialog.pinned);
        }
        if (ids.isEmpty()) {
            toast("Tidak ada group di daftar chat");
            return;
        }
        boolean[] checked = new boolean[ids.size()];
        for (int i = 0; i < checked.length; i++) checked[i] = picked.get(i);
        systemDialog(f.getParentActivity())
                .setTitle("Centang = keluar (hapus centang = kecualikan)")
                .setMultiChoiceItems(labels.toArray(new CharSequence[0]), checked, (d, which, value) -> checked[which] = value)
                .setPositiveButton("Lanjut", (d, w) -> confirmLeave(f, ids, labels, checked))
                .setNegativeButton("Batal", null)
                .show();
    }

    private static void confirmLeave(BaseFragment f, java.util.ArrayList<Long> ids, java.util.ArrayList<String> labels, boolean[] checked) {
        java.util.ArrayList<Long> targets = new java.util.ArrayList<>();
        StringBuilder names = new StringBuilder();
        for (int i = 0; i < checked.length; i++) {
            if (!checked[i]) continue;
            targets.add(ids.get(i));
            names.append("- ").append(labels.get(i)).append('\n');
        }
        if (targets.isEmpty()) {
            toast("Tidak ada yang dipilih");
            return;
        }
        systemDialog(f.getParentActivity())
                .setTitle("Keluar dari " + targets.size() + " group?")
                .setMessage("Tidak bisa dibatalkan setelah keluar. Group privat butuh undangan lagi untuk masuk.\n\n" + names)
                .setPositiveButton("Keluar", (d, w) -> {
                    if (leaving) return;
                    leaving = true;
                    toast("Keluar satu per satu, jangan tutup aplikasi");
                    leaveNext(f.getMessagesController(), f.getUserConfig().getClientUserId(), targets, 0);
                })
                .setNegativeButton("Batal", null)
                .show();
    }

    // diberi jeda supaya tidak kena batas flood dari Telegram
    private static void leaveNext(org.telegram.messenger.MessagesController controller, long selfId, java.util.ArrayList<Long> targets, int index) {
        if (!leaving) return;
        if (index >= targets.size()) {
            leaving = false;
            toast("Selesai, " + targets.size() + " group diproses");
            return;
        }
        TLRPC.User self = controller.getUser(selfId);
        if (self != null) controller.deleteParticipantFromChat(targets.get(index), self);
        AndroidUtilities.runOnUIThread(() -> leaveNext(controller, selfId, targets, index + 1), 3000);
    }

    // ---- kunci aplikasi pakai sidik jari atau PIN/pola/password HP ----
    private static final long LOCK_GRACE = 30_000;
    private static boolean unlocked;
    private static boolean prompting;
    private static long leftAt;
    private static android.app.Dialog cover;
    private static android.app.Activity coverOwner;

    public static boolean appLockEnabled() {
        return prefs().getBoolean("applock", false);
    }

    private static boolean phoneSecured() {
        android.app.KeyguardManager keyguard = (android.app.KeyguardManager)
                ApplicationLoader.applicationContext.getSystemService(Context.KEYGUARD_SERVICE);
        return keyguard != null && keyguard.isDeviceSecure();
    }

    private static void toggleAppLock(BaseFragment f) {
        boolean enabled = appLockEnabled();
        if (!enabled && !phoneSecured()) {
            toast("Pasang dulu PIN, pola, password, atau sidik jari di HP");
            return;
        }
        authenticate(enabled ? "Matikan kunci aplikasi" : "Aktifkan kunci aplikasi", () -> {
            unlocked = true;
            leftAt = 0;
            prefs().edit().putBoolean("applock", !enabled).apply();
            toast(enabled ? "Kunci aplikasi mati" : "Kunci aplikasi aktif (mengunci setelah 30 detik ditinggal)");
        }, () -> {});
    }

    public static void lockPause() {
        if (unlocked) leftAt = android.os.SystemClock.elapsedRealtime();
    }

    public static void lockResume(android.app.Activity activity) {
        // kalau kunci layar HP sudah dihapus, jangan sampai pemilik terkunci selamanya
        if (!appLockEnabled() || !phoneSecured()) return;
        if (unlocked && leftAt > 0 && android.os.SystemClock.elapsedRealtime() - leftAt > LOCK_GRACE) unlocked = false;
        leftAt = 0;
        if (unlocked) return;
        if (cover != null && coverOwner == activity && cover.isShowing()) return;
        showCover(activity);
        promptUnlock();
    }

    private static void showCover(android.app.Activity activity) {
        android.app.Dialog dialog = new android.app.Dialog(activity, android.R.style.Theme_DeviceDefault_NoActionBar);
        android.widget.Button button = new android.widget.Button(activity);
        button.setText("Buka kunci Temygram");
        button.setOnClickListener(v -> {
            prompting = false;
            promptUnlock();
        });
        android.widget.FrameLayout layout = new android.widget.FrameLayout(activity);
        layout.setBackgroundColor(Color.BLACK);
        layout.addView(button, new android.widget.FrameLayout.LayoutParams(-2, -2, android.view.Gravity.CENTER));
        dialog.setContentView(layout);
        dialog.setCancelable(false);
        dialog.setOnKeyListener((d, keyCode, event) -> {
            if (keyCode == android.view.KeyEvent.KEYCODE_BACK) {
                if (event.getAction() == android.view.KeyEvent.ACTION_UP) activity.moveTaskToBack(true);
                return true;
            }
            return false;
        });
        dialog.show();
        if (dialog.getWindow() != null) dialog.getWindow().setLayout(-1, -1);
        cover = dialog;
        coverOwner = activity;
        prompting = false;
    }

    private static void promptUnlock() {
        if (prompting) return;
        prompting = true;
        authenticate("Buka Temygram", () -> {
            prompting = false;
            unlocked = true;
            leftAt = 0;
            try {
                if (cover != null) cover.dismiss();
            } catch (Exception ignored) {
            }
            cover = null;
            coverOwner = null;
        }, () -> prompting = false);
    }

    // ---- pantau nama dan username ----''')

edit(L, "        super.onResume();\n        WidgetMedia.onAppPaused(false);\n",
     "        super.onResume();\n        TemyTools.lockResume(this);\n        WidgetMedia.onAppPaused(false);\n")
edit(L, "        super.onPause();\n        isResumed = false;\n        WidgetMedia.onAppPaused(true);\n",
     "        super.onPause();\n        TemyTools.lockPause();\n        isResumed = false;\n        WidgetMedia.onAppPaused(true);\n")
print("Keluar massal dan kunci aplikasi sukses")

# ===== Gaya tema: neubrutalism, neon brutalism, bento, terminal =====
(root / (J + "ui/TemyStyle.java")).write_text(r'''package org.telegram.ui;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.view.View;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.FileLog;
import org.telegram.messenger.MessagesController;
import org.telegram.messenger.NotificationCenter;
import org.telegram.messenger.SharedConfig;
import org.telegram.ui.ActionBar.AlertDialog;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.Theme;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;

public class TemyStyle {
    private static final class Style {
        final String name;
        final boolean dark;
        final int bg, card, header, text, sub, accent, onAccent, in, out, line, shadow, radius;
        final float stroke, drop;

        Style(String name, boolean dark, int bg, int card, int header, int text, int sub, int accent, int onAccent,
              int in, int out, int line, int shadow, int radius, float stroke, float drop) {
            this.name = name;
            this.dark = dark;
            this.bg = bg;
            this.card = card;
            this.header = header;
            this.text = text;
            this.sub = sub;
            this.accent = accent;
            this.onAccent = onAccent;
            this.in = in;
            this.out = out;
            this.line = line;
            this.shadow = shadow;
            this.radius = radius;
            this.stroke = stroke;
            this.drop = drop;
        }

        String file() {
            return "Temy " + name + ".attheme";
        }
    }

    private static final Style[] STYLES = {
            new Style("Neubrutalism", false, 0xFFFFF4E0, 0xFFFFFFFF, 0xFFFFD23F, 0xFF111111, 0xFF4A4A4A, 0xFFE8336D, 0xFFFFFFFF,
                    0xFFFFFFFF, 0xFFA7F3D0, 0xFF111111, 0xFF111111, 4, 2f, 4f),
            new Style("Neon Brutalism", true, 0xFF0A0A0F, 0xFF14141C, 0xFF0A0A0F, 0xFFF5F5F5, 0xFFA9A9BC, 0xFF39FF14, 0xFF000000,
                    0xFF14141C, 0xFF2B1033, 0xFF39FF14, 0xFFFF2BD6, 4, 1.5f, 3.5f),
            new Style("Bento Terang", false, 0xFFECEEF3, 0xFFFFFFFF, 0xFFECEEF3, 0xFF17181C, 0xFF6B6F7B, 0xFF5B5BD6, 0xFFFFFFFF,
                    0xFFFFFFFF, 0xFFDDDBFF, 0xFFDDE0E8, 0x00000000, 18, 1f, 0f),
            new Style("Bento Gelap", true, 0xFF0F1014, 0xFF1B1D24, 0xFF0F1014, 0xFFECEDF2, 0xFF9297A6, 0xFF8B8BFF, 0xFF10101A,
                    0xFF1B1D24, 0xFF2E2D5C, 0xFF2A2D37, 0x00000000, 18, 1f, 0f),
            new Style("Terminal", true, 0xFF000000, 0xFF050B05, 0xFF000000, 0xFF33FF66, 0xFF1FA845, 0xFF33FF66, 0xFF000000,
                    0xFF071207, 0xFF0E2A12, 0xFF1FA845, 0x00000000, 2, 1f, 0f),
    };

    private static final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
    private static final Paint border = new Paint(Paint.ANTI_ALIAS_FLAG);
    private static final RectF rect = new RectF();

    private static SharedPreferences prefs() {
        return ApplicationLoader.applicationContext.getSharedPreferences("temy", Context.MODE_PRIVATE);
    }

    // gaya hanya aktif kalau tema yang sedang dipakai memang tema Temy
    private static Style active() {
        Theme.ThemeInfo info = Theme.getActiveTheme();
        if (info == null || info.name == null || !info.name.startsWith("Temy ")) return null;
        for (Style s : STYLES) {
            if (s.file().equals(info.name)) return s;
        }
        return null;
    }

    public static boolean bordered() {
        return active() != null;
    }

    public static void bubbleBorder(Canvas canvas, Path path) {
        Style s = active();
        if (s == null) return;
        border.setStyle(Paint.Style.STROKE);
        border.setStrokeWidth(AndroidUtilities.dpf2(s.stroke));
        border.setColor(s.line);
        canvas.drawPath(path, border);
    }

    private static void cardBounds(Style s, View view) {
        float side = AndroidUtilities.dpf2(6), top = AndroidUtilities.dpf2(3);
        rect.set(side, top, view.getWidth() - side - AndroidUtilities.dpf2(s.drop), view.getHeight() - top - AndroidUtilities.dpf2(s.drop));
    }

    public static void rowBackground(Canvas canvas, View view) {
        Style s = active();
        if (s == null) return;
        cardBounds(s, view);
        float r = AndroidUtilities.dpf2(s.radius);
        if (s.drop > 0) {
            float d = AndroidUtilities.dpf2(s.drop);
            rect.offset(d, d);
            fill.setColor(s.shadow);
            canvas.drawRoundRect(rect, r, r, fill);
            rect.offset(-d, -d);
        }
        fill.setColor(s.card);
        canvas.drawRoundRect(rect, r, r, fill);
    }

    public static void rowBorder(Canvas canvas, View view) {
        Style s = active();
        if (s == null) return;
        cardBounds(s, view);
        float r = AndroidUtilities.dpf2(s.radius);
        border.setStyle(Paint.Style.STROKE);
        border.setStrokeWidth(AndroidUtilities.dpf2(s.stroke));
        border.setColor(s.line);
        canvas.drawRoundRect(rect, r, r, border);
    }

    public static void menu(BaseFragment f) {
        CharSequence[] items = new CharSequence[STYLES.length + 1];
        items[0] = "Bawaan Telegram";
        for (int i = 0; i < STYLES.length; i++) items[i + 1] = STYLES[i].name;
        new AlertDialog.Builder(f.getParentActivity()).setTitle("Gaya tema").setItems(items, (d, which) -> {
            if (which == 0) restore();
            else apply(STYLES[which - 1]);
        }).show();
    }

    private static void apply(Style s) {
        try {
            Context context = ApplicationLoader.applicationContext;
            SharedPreferences.Editor editor = prefs().edit();
            if (active() == null) {
                // simpan tema lama supaya bisa dikembalikan
                editor.putString("old_theme", Theme.getActiveTheme().getKey())
                        .putInt("old_night", Theme.selectedAutoNightType)
                        .putInt("old_radius", SharedConfig.bubbleRadius);
            }
            editor.apply();

            File source = new File(context.getCacheDir(), "temy_style_source");
            try (FileOutputStream out = new FileOutputStream(source)) {
                if (s.dark) {
                    // dasar gelap bawaan Telegram, supaya tidak ada sisa warna terang
                    try (InputStream in = context.getAssets().open("night.attheme")) {
                        byte[] buffer = new byte[8192];
                        ByteArrayOutputStream base = new ByteArrayOutputStream();
                        int n;
                        while ((n = in.read(buffer)) > 0) base.write(buffer, 0, n);
                        out.write(base.toByteArray());
                        out.write('\n');
                    }
                }
                out.write(colors(s).getBytes("UTF-8"));
            }

            setNightType(Theme.AUTO_NIGHT_TYPE_NONE);
            setRadius(s.radius);
            Theme.ThemeInfo info = Theme.applyThemeFile(source, s.file(), null, false);
            if (info != null) refresh(info);
        } catch (Exception e) {
            FileLog.e(e);
            android.widget.Toast.makeText(ApplicationLoader.applicationContext, "Gagal memasang tema", android.widget.Toast.LENGTH_LONG).show();
        }
    }

    private static void restore() {
        Theme.ThemeInfo old = Theme.getTheme(prefs().getString("old_theme", "Blue"));
        if (old == null) old = Theme.getTheme("Blue");
        if (old == null) return;
        setRadius(prefs().getInt("old_radius", 17));
        Theme.applyTheme(old);
        refresh(old);
        setNightType(prefs().getInt("old_night", Theme.AUTO_NIGHT_TYPE_NONE));
        Theme.checkAutoNightThemeConditions();
    }

    private static void setNightType(int type) {
        Theme.selectedAutoNightType = type;
        Theme.saveAutoNightThemeConfig();
    }

    private static void setRadius(int radius) {
        SharedConfig.bubbleRadius = radius;
        MessagesController.getGlobalMainSettings().edit().putInt("bubbleRadius", radius).apply();
    }

    private static void refresh(Theme.ThemeInfo info) {
        NotificationCenter.getGlobalInstance().postNotificationName(NotificationCenter.needSetDayNightTheme, info, false, null, -1);
    }

    private static void put(StringBuilder out, int color, String... keys) {
        for (String key : keys) out.append(key).append('=').append(String.format("#%08X", color)).append('\n');
    }

    private static String colors(Style s) {
        StringBuilder out = new StringBuilder();
        put(out, s.bg, "windowBackgroundWhite", "chat_wallpaper", "dialogBackground");
        put(out, s.dark ? 0xFF000000 : blend(s.bg, 0xFF000000, 0.06f), "windowBackgroundGray");
        put(out, s.card, "actionBarDefaultSubmenuBackground", "chat_messagePanelBackground", "chat_emojiPanelBackground");
        put(out, s.text, "windowBackgroundWhiteBlackText", "chats_name", "chats_nameArchived", "dialogTextBlack",
                "actionBarDefaultSubmenuItem", "actionBarDefaultSubmenuItemIcon", "chat_messageTextIn", "chat_messageTextOut",
                "chat_messagePanelText");
        put(out, s.sub, "windowBackgroundWhiteGrayText", "windowBackgroundWhiteGrayText2", "windowBackgroundWhiteGrayText3",
                "windowBackgroundWhiteGrayText4", "windowBackgroundWhiteHintText", "windowBackgroundWhiteGrayIcon",
                "chats_message", "chats_messageArchived", "chats_date", "chat_inTimeText", "chat_outTimeText",
                "chat_messagePanelHint", "chat_messagePanelIcons");
        put(out, s.header, "actionBarDefault", "actionBarDefaultArchived");
        int headerText = s.header == 0xFFFFD23F ? 0xFF111111 : s.text;
        put(out, headerText, "actionBarDefaultTitle", "actionBarDefaultArchivedTitle", "actionBarDefaultIcon",
                "actionBarDefaultArchivedIcon", "actionBarDefaultSubtitle");
        put(out, s.accent, "windowBackgroundWhiteBlueHeader", "windowBackgroundWhiteBlueText", "windowBackgroundWhiteBlueText4",
                "windowBackgroundWhiteValueText", "windowBackgroundWhiteBlueIcon", "chats_unreadCounter", "chats_actionBackground",
                "chats_actionPressedBackground", "chat_messagePanelSend", "featuredStickers_addButton", "switchTrackChecked",
                "radioBackgroundChecked", "checkbox", "chat_messageLinkIn", "chat_messageLinkOut", "chat_inReplyNameText",
                "chat_outReplyNameText", "chat_inReplyLine", "chat_outReplyLine", "chat_outSentCheck", "chat_outSentCheckRead",
                "chats_sentCheck", "chats_sentReadCheck", "dialogTextBlue", "windowBackgroundWhiteInputFieldActivated");
        put(out, s.onAccent, "chats_unreadCounterText", "chats_actionIcon", "featuredStickers_buttonText", "checkboxCheck");
        put(out, s.in, "chat_inBubble");
        put(out, s.out, "chat_outBubble");
        put(out, 0x00000000, "divider");
        put(out, (s.accent & 0x00FFFFFF) | 0x1E000000, "chats_pinnedOverlay");
        return out.toString();
    }

    private static int blend(int a, int b, float t) {
        int r = Math.round(((a >> 16) & 255) * (1 - t) + ((b >> 16) & 255) * t);
        int g = Math.round(((a >> 8) & 255) * (1 - t) + ((b >> 8) & 255) * t);
        int bl = Math.round((a & 255) * (1 - t) + (b & 255) * t);
        return 0xFF000000 | (r << 16) | (g << 8) | bl;
    }
}
''', encoding="utf-8")

edit(T, '''                appLockEnabled() ? "Kunci aplikasi: ON" : "Kunci aplikasi: OFF"};
''', '''                appLockEnabled() ? "Kunci aplikasi: ON" : "Kunci aplikasi: OFF",
                "Gaya tema"};
''')
edit(T, r'''            } else {
                toggleAppLock(f);
            }
''', r'''            } else if (which == 6) {
                toggleAppLock(f);
            } else {
                TemyStyle.menu(f);
            }
''')

M = J + "ui/ActionBar/MessageDrawable.java"
edit(M, "if (paintToUse == null && paint.getStyle() == Paint.Style.FILL && gradientShader == null && overrideRoundRadius == 0 && overrideRounding <= 0) {",
     "if (paintToUse == null && paint.getStyle() == Paint.Style.FILL && gradientShader == null && overrideRoundRadius == 0 && overrideRounding <= 0 && !org.telegram.ui.TemyStyle.bordered()) {")
edit(M, "        canvas.drawPath(path, p);\n", "        canvas.drawPath(path, p);\n        if (paintToUse == null) org.telegram.ui.TemyStyle.bubbleBorder(canvas, path);\n")

edit(J + "ui/Cells/DialogCell.java", "    protected void onDraw(Canvas canvas) {\n        if (currentDialogId == 0 && customDialog == null) {\n",
     """    public void draw(Canvas canvas) {
        org.telegram.ui.TemyStyle.rowBackground(canvas, this);
        super.draw(canvas);
        org.telegram.ui.TemyStyle.rowBorder(canvas, this);
    }

    @Override
    protected void onDraw(Canvas canvas) {
        if (currentDialogId == 0 && customDialog == null) {
""")
print("Gaya tema sukses")
