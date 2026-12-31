
import os
import secrets
from pathlib import Path
from functools import wraps

from flask import (
    Flask, request, redirect, url_for,
    session, send_from_directory, abort,
    render_template_string, flash
)
from werkzeug.utils import secure_filename

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY", secrets.token_hex(32)
)

app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024

# Storage
BASE = Path(os.environ.get("STORAGE_DIR", "/tmp/fares_server"))
FILES = BASE / "files"
WEBSITES = BASE / "websites"

FILES.mkdir(parents=True, exist_ok=True)
WEBSITES.mkdir(parents=True, exist_ok=True)

PASSWORD = os.environ.get("PANEL_PASSWORD")

# Safe path protection
def safe_path(base, name):
    target = (base / name).resolve()
    root = base.resolve()

    if target != root and root not in target.parents:
        abort(403)

    return target


def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not session.get("logged"):
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper


PAGE = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>FARES MINI SERVER ULTRA</title>
<style>
*{box-sizing:border-box}
body{
 margin:0;background:#080d16;color:white;
 font-family:Arial;padding:15px
}
main{max-width:850px;margin:auto}
header{
 background:#122139;padding:20px;
 border-radius:15px;text-align:center;
 border:1px solid #284968;margin-bottom:15px
}
h1{color:#00e5a0;font-size:23px}
.box{
 background:#111d30;padding:15px;
 border-radius:12px;margin-bottom:15px;
 border:1px solid #263b54
}
button,.btn{
 background:#00c994;color:#00180f;
 padding:11px;border:0;border-radius:8px;
 font-weight:bold;cursor:pointer;text-decoration:none;
 display:inline-block;margin:3px
}
.red{background:#ed4358;color:white}
.blue{background:#2879dc;color:white}
input,select{
 width:100%;padding:12px;margin:7px 0;
 background:#080d16;color:white;
 border:1px solid #34516e;border-radius:8px
}
.item{
 background:#0a1423;padding:12px;
 border-radius:9px;margin:8px 0;
 display:flex;flex-wrap:wrap;align-items:center;
 justify-content:space-between;gap:8px
}
.small{font-size:12px;color:#9eb2c9}
a{color:#63d9ff}
h3{color:#00e5a0}
.msg{color:#ffd166}
</style>
</head>
<body>
<main>
<header>
<h1>FARES MINI SERVER ULTRA</h1>
<div class="small">Advanced File & Website Manager</div>
<div>SERVER STATUS: ONLINE</div>
</header>

{% if logged %}
<div class="box">
<h3>لوحة التحكم</h3>
<p>مرحباً بك في FARES SERVER</p>
<a class="btn red" href="/logout">تسجيل الخروج</a>
</div>

{% with messages = get_flashed_messages() %}
{% for message in messages %}
<p class="msg">{{message}}</p>
{% endfor %}
{% endwith %}

<div class="box">
<h3>إدارة الملفات</h3>
<a class="btn" href="/?area=files">ملفاتي</a>
<a class="btn blue" href="/?area=websites">مواقعي</a>

<form action="/upload" method="post"
 enctype="multipart/form-data">
<input type="hidden" name="area" value="{{area}}">
<input type="hidden" name="csrf" value="{{csrf}}">
<input type="file" name="file" required>
<button type="submit">رفع الملف</button>
</form>

<form action="/mkdir" method="post">
<input type="hidden" name="area" value="{{area}}">
<input type="hidden" name="csrf" value="{{csrf}}">
<input name="folder" placeholder="اسم المجلد الجديد" required>
<button type="submit">إنشاء مجلد</button>
</form>

<h3>{{ "ملفاتي" if area == "files" else "مواقعي" }}</h3>

{% if current %}
<a href="/?area={{area}}&path={{parent}}">⬅ المجلد السابق</a>
{% endif %}

{% for item in items %}
<div class="item">
<div>
{% if item.is_dir %}
📁 <b>{{item.name}}/</b>
{% else %}
📄 <b>{{item.name}}</b>
{% endif %}
</div>
<div>
{% if item.is_dir %}
<a class="btn blue"
 href="/?area={{area}}&path={{item.path}}">
فتح</a>
{% else %}
<a class="btn blue"
 href="/download/{{area}}/{{item.path}}">
تنزيل</a>
{% endif %}

{% if area == "websites" and item.name.endswith('.html') %}
<a class="btn" href="/site/{{item.path}}" target="_blank">فتح الموقع</a>
{% endif %}

<form action="/delete" method="post" style="display:inline">
<input type="hidden" name="csrf" value="{{csrf}}">
<input type="hidden" name="area" value="{{area}}">
<input type="hidden" name="path" value="{{item.path}}">
<button class="red" type="submit"
 onclick="return confirm('هل تريد الحذف؟')">حذف</button>
</form>
</div>
</div>
{% else %}
<p class="small">المجلد فارغ</p>
{% endfor %}
</div>

<div class="box">
<h3>معلومات السيرفر</h3>
<p>Files: {{files_count}}</p>
<p>Websites: {{sites_count}}</p>
<p>Storage: {{storage}}</p>
</div>

{% else %}
<div class="box">
<h3>تسجيل الدخول</h3>
<form method="post">
<input type="password" name="password"
 placeholder="كلمة مرور لوحة التحكم" required>
<button type="submit">دخول</button>
</form>
</div>
{% endif %}
</main>
</body>
</html>
"""


def count_files(folder):
    return sum(1 for p in folder.rglob("*") if p.is_file())


@app.route("/", methods=["GET"])
def home():
    if not session.get("logged"):
        return redirect(url_for("login"))

    area = request.args.get("area", "files")
    if area not in ("files", "websites"):
        abort(400)

    base = FILES if area == "files" else WEBSITES
    current = request.args.get("path", "")
    folder = safe_path(base, current)

    if not folder.is_dir():
        abort(404)

    items = []
    for p in sorted(folder.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
        items.append({
            "name": p.name,
            "is_dir": p.is_dir(),
            "path": p.relative_to(base).as_posix()
        })

    parent = Path(current).parent.as_posix()
    if parent == ".":
        parent = ""

    return render_template_string(
        PAGE,
        logged=True,
        area=area,
        items=items,
        current=current,
        parent=parent,
        csrf=session["csrf"],
        files_count=count_files(FILES),
        sites_count=count_files(WEBSITES),
        storage=str(BASE)
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if not PASSWORD:
            return "Set PANEL_PASSWORD in server environment first.", 503

        if secrets.compare_digest(
            request.form.get("password", ""),
            PASSWORD
        ):
            session.clear()
            session["logged"] = True
            session["csrf"] = secrets.token_hex(24)
            return redirect(url_for("home"))

        return "كلمة المرور غير صحيحة", 401

    return render_template_string(
        PAGE, logged=False
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


def check_csrf():
    if not session.get("logged"):
        abort(401)
    if not secrets.compare_digest(
        request.form.get("csrf", ""),
        session.get("csrf", "")
    ):
        abort(403)


@app.route("/upload", methods=["POST"])
@login_required
def upload():
    check_csrf()

    area = request.form.get("area")
    base = FILES if area == "files" else WEBSITES if area == "websites" else None

    if base is None:
        abort(400)

    file = request.files.get("file")
    if not file or not file.filename:
        abort(400)

    name = secure_filename(file.filename)
    if not name:
        abort(400)

    folder = safe_path(base, request.args.get("path", ""))
    # Upload to root by default
    target = folder / name

    if target.exists():
        flash("يوجد ملف بنفس الاسم")
        return redirect(url_for("home", area=area))

    file.save(target)
    flash("تم رفع الملف بنجاح")
    return redirect(url_for("home", area=area))


@app.route("/mkdir", methods=["POST"])
@login_required
def mkdir():
    check_csrf()

    area = request.form.get("area")
    base = FILES if area == "files" else WEBSITES if area == "websites" else None

    if base is None:
        abort(400)

    name = secure_filename(request.form.get("folder", ""))
    if not name:
        abort(400)

    (base / name).mkdir(exist_ok=True)
    flash("تم إنشاء المجلد")
    return redirect(url_for("home", area=area))


@app.route("/delete", methods=["POST"])
@login_required
def delete():
    check_csrf()

    area = request.form.get("area")
    base = FILES if area == "files" else WEBSITES if area == "websites" else None

    if base is None:
        abort(400)

    target = safe_path(base, request.form.get("path", ""))

    if target.is_file():
        target.unlink()
        flash("تم حذف الملف")
    elif target.is_dir() and not any(target.iterdir()):
        target.rmdir()
        flash("تم حذف المجلد الفارغ")
    else:
        flash("لا يمكن حذف مجلد غير فارغ")

    return redirect(url_for("home", area=area))


@app.route("/download/<area>/<path:name>")
@login_required
def download(area, name):
    base = FILES if area == "files" else WEBSITES if area == "websites" else None
    if base is None:
        abort(400)

    target = safe_path(base, name)
    if not target.is_file():
        abort(404)

    return send_from_directory(
        target.parent, target.name, as_attachment=True
    )


@app.route("/site/<path:name>")
def website(name):
    target = safe_path(WEBSITES, name)
    if not target.is_file():
        abort(404)

    return send_from_directory(target.parent, target.name)


@app.errorhandler(413)
def too_large(error):
    return "حجم الملف أكبر من الحد المسموح (100MB)", 413


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
