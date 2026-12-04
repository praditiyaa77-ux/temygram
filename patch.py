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
