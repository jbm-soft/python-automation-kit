from pathlib import Path
import re

root = Path(__file__).resolve().parents[1] / "public" / "legacy"
files = ["online_sseugi.html", "online_sseugi02.html", "online_sseugi03.html"]

header = """	<div id="Header" class="">
	<div id="GNBmenu" class="header_inner wrap">
		<h1 class="logo"><a href="index.html">GLT</a></h1>
		<div class="m_login_button">
			<a href="index.html">견적목록</a>
		</div>
		<div id="gnb" class="">
			<div class="m_button"></div>
			<ul class="gnb_list">
				<li class="boxlink"><a href="online_sseugi.html">직하</a></li>
				<li class="boxlink"><a href="online_sseugi02.html">패브릭</a></li>
				<li class="boxlink"><a href="online_sseugi03.html">비조명</a></li>
				<li class="boxlink"><a href="admin.html">관리자</a></li>
				<li class="last boxlink"><a href="work-order.html">작업지시서</a></li>
			</ul>
		</div>
		<div class="header_utilarea">
			<ul>
				<li class="btn_edit"><a href="admin.html">단가관리</a></li>
			</ul>
		</div>
		<div class="Mgnb_back"></div>
	</div>
	<div class="gnb_back"></div>
</div>
<!-- //Header -->"""

banner = """<div style="background:#1a3a5c;color:#fff;text-align:center;padding:10px 12px;font-size:13px;position:sticky;top:0;z-index:9999;font-family:'Noto Sans KR',sans-serif;">
  GLT 시연 ·
  <a href="index.html" style="color:#9fd0ff;margin:0 6px;">목록</a>
  <a href="online_sseugi.html" style="color:#9fd0ff;margin:0 6px;">직하</a>
  <a href="online_sseugi02.html" style="color:#9fd0ff;margin:0 6px;">패브릭</a>
  <a href="online_sseugi03.html" style="color:#9fd0ff;margin:0 6px;">비조명</a>
  <a href="admin.html" style="color:#ffd27a;margin:0 6px;">관리자</a>
  <a href="work-order.html" style="color:#ffd27a;margin:0 6px;">작업지시서</a>
</div>"""

for name in files:
    p = root / name
    t = p.read_text(encoding="utf-8")

    # Replace Header block (from <div id="Header" through <!-- //Header -->)
    t2, n = re.subn(
        r'[ \t]*<div id="Header"[^>]*>[\s\S]*?<!-- //Header -->',
        header,
        t,
        count=1,
    )
    if n:
        t = t2
        print(name, "header", n)
    else:
        print(name, "header NOT FOUND")

    # Sticky banner
    t2, n = re.subn(
        r'<div style="background:#1a3a5c;[\s\S]*?</div>\s*\n\s*\n\s*<div id="wrap"',
        banner + '\n\n\n<div id="wrap"',
        t,
        count=1,
    )
    if n:
        t = t2
        print(name, "banner", n)

    # Remove 제품사양 block
    t2, n = re.subn(
        r'\s*<div id="" class="sublinkarea sublinkareaB">\s*<a href="/inq/[^"]+">제품사양 설치사례 보기</a>\s*</div>',
        "",
        t,
        count=1,
    )
    if n:
        t = t2
        print(name, "product link", n)

    # 다른제품견적 -> 목록
    t = t.replace('href="/index.htm#PRODUCT"', 'href="index.html"')
    t = t.replace(">다른제품견적<", ">다른제품 견적<")

    # Footer logo home
    t = t.replace('<a href="/"><img src="image/logo_bottom.png"', '<a href="index.html"><img src="image/logo_bottom.png"')

    # Privacy / mail dead links soften
    t = t.replace('href="/customer/privacypolicy.htm"', 'href="index.html"')
    t = t.replace('href="/customer/online_sseugi.php"', 'href="mailto:glt5555@naver.com"')

    # Cache buster comment near title
    if "demo-nav-v2" not in t:
        t = t.replace("</title>", "</title>\n<!-- demo-nav-v2 -->", 1)

    p.write_text(t, encoding="utf-8")
    print("saved", name)
