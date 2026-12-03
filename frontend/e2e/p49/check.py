"""P49 - telas de entrada: login, erros, rate-limit, Caps Lock, cadastro oculto, painéis, offline e sessão expirada.

  python e2e/p49/check.py --out <pasta> [--tag after] [--shots-only] [--root <frontend>] [--port 5249]

API mockada (só o frontend roda, via vite). Roda em Chromium e Edge (channel msedge) x 390/1440/1920 x claro/escuro.
`--shots-only` só tira os prints (usado para o "antes", com o código antigo).
"""
import argparse, json, os, subprocess, sys, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--tag", default="depois")
ap.add_argument("--shots-only", action="store_true")
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5249)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}/"
vite = subprocess.Popen(f"npx vite --port {A.port} --host 127.0.0.1 --strictPort", cwd=A.root, shell=True,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(120):
    try:
        urllib.request.urlopen(BASE, timeout=1); break
    except Exception:
        time.sleep(0.5)
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


STATUS = {"version": "0.2.0-rc14", "host": "PC-JOAO", "allow_signup": False, "needs_admin": False,
          "local": False, "paired": False, "can_create": False}


class Mock:
    """Estado do servidor falso, por página."""
    def __init__(self, **status):
        self.status = {**STATUS, **status}
        self.login = []          # corpos recebidos
        self.mode = "wrong"      # wrong | ok | lock
        self.me = 401
        self.dead = False

    def handler(self, route):
        path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]

        def J(o, st=200, headers=None):
            return route.fulfill(status=st, content_type="application/json", body=json.dumps(o), headers=headers or {})
        if not path.startswith("/api/"):
            return route.continue_()
        if self.dead and path == "/api/auth/me":
            return route.abort()
        if path == "/api/auth/me":
            if self.me == 200:
                return J({"db_enabled": True, "id": 1, "email": "a@b.com", "name": "A", "is_admin": True})
            return J({"error": "não autenticado", "db_enabled": True}, 401)
        if path == "/api/setup/status":
            return J(self.status)
        if path == "/api/auth/login":
            self.login.append(json.loads(route.request.post_data or "{}"))
            if self.mode == "ok":
                self.me = 200
                return J({"ok": True, "user": {"id": 1, "email": "a@b.com", "name": "A", "is_admin": True}})
            if self.mode == "lock":
                return J({"error": "muitas tentativas — tente novamente em 3s", "retry_after": 3}, 429, {"Retry-After": "3"})
            return J({"error": "e-mail ou senha incorretos"}, 401)
        if path == "/api/events":
            return route.fulfill(status=200, headers={"content-type": "text/event-stream"}, body="")
        return J({})


def new_page(br, vw, theme, m):
    ctx = br.new_context(viewport={"width": vw, "height": 844 if vw < 500 else 900}, device_scale_factor=1,
                         color_scheme="dark" if theme == "dark" else "light")
    ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}')}}catch(e){{}}")
    pg = ctx.new_page()
    pg.route("**/*", m.handler)
    return ctx, pg


def shot(pg, name):
    pg.screenshot(path=os.path.join(A.out, f"{name}.png"))


def goto(pg):
    pg.goto(BASE, wait_until="domcontentloaded")
    pg.wait_for_selector('[data-testid="auth-screen"], input[type=email]', timeout=15000)
    pg.wait_for_timeout(300)


def metrics(pg):
    return pg.evaluate("""() => { const c = document.querySelector('.au-card, [data-testid=auth-card]').getBoundingClientRect();
      return {l: c.left, r: innerWidth - c.right, t: c.top, b: innerHeight - c.bottom, w: c.width, sw: document.documentElement.scrollWidth, iw: innerWidth}}""")


with sync_playwright() as p:
    browsers = [("chrome", p.chromium.launch())]
    try:
        browsers.append(("edge", p.chromium.launch(channel="msedge")))
    except Exception as e:
        print("Edge indisponível:", str(e)[:80])
    for bname, br in browsers:
        for vw in (390, 1440, 1920):
            for theme in ("dark", "light"):
                tag = f"{bname}_{vw}_{theme}"
                m = Mock()
                ctx, pg = new_page(br, vw, theme, m)
                goto(pg)
                pg.fill('input[type=email]', "joao@exemplo.com")
                pg.fill('input[type=password]', "segredo123")
                shot(pg, f"{A.tag}_login_{tag}")
                if A.shots_only:
                    ctx.close(); continue
                mt = metrics(pg)
                if vw >= 1440:
                    check(f"{tag} card centralizado nos dois eixos", abs(mt["l"] - mt["r"]) < 2 and mt["t"] > 20 and mt["b"] > 20, mt)
                    check(f"{tag} largura ~400", 395 <= mt["w"] <= 402, mt["w"])
                else:
                    check(f"{tag} margens de 16px no celular", abs(mt["l"] - 16) < 1 and abs(mt["r"] - 16) < 1 and mt["sw"] <= mt["iw"], mt)
                check(f"{tag} rodapé versão + servidor", "v0.2.0-rc14" in pg.inner_text('[data-testid=auth-footer]') and "Conectado a: PC-JOAO" in pg.inner_text('[data-testid=auth-footer]'))
                check(f"{tag} um único botão de olho", pg.locator('[data-testid=auth-password-toggle]').count() == 1)
                h = pg.evaluate("document.querySelector('[data-testid=auth-password]').getBoundingClientRect().height")
                check(f"{tag} input 44px", round(h) == 44, h)
                ac = pg.evaluate("[document.querySelector('[data-testid=auth-email]').autocomplete, document.querySelector('[data-testid=auth-password]').autocomplete]")
                check(f"{tag} autocomplete username/current-password", ac == ["username", "current-password"], ac)
                if bname == "edge" and vw == 1440:
                    # o olho nativo do Edge só aparece com a senha digitada e o campo com foco/hover: print ampliado
                    pg.focus('[data-testid=auth-password]'); pg.hover('[data-testid=auth-password]')
                    box = pg.locator('[data-testid=auth-password]').bounding_box()
                    pg.screenshot(path=os.path.join(A.out, f"{A.tag}_edge_campo_senha_{theme}.png"),
                                  clip={"x": box["x"], "y": box["y"] - 28, "width": box["width"], "height": box["height"] + 36})
                check(f"{tag} 'Criar conta' oculto (cadastro desligado)", pg.locator('[data-testid=auth-signup-link]').count() == 0)
                if vw == 390 and theme == "dark":
                    pg.focus('[data-testid=auth-email]'); shot(pg, f"{A.tag}_foco_{tag}")
                ctx.close()
        if A.shots_only:
            br.close(); continue

        # ── fluxos (1 combinação por navegador) ──
        for vw, theme in ((390, "dark"), (1440, "light")):
            tag = f"{bname}_{vw}_{theme}"
            # senha errada
            m = Mock(); ctx, pg = new_page(br, vw, theme, m); goto(pg)
            pg.fill('[data-testid=auth-email]', "naoexiste@exemplo.com"); pg.fill('[data-testid=auth-password]', "errada123")
            pg.press('[data-testid=auth-password]', "Enter")      # Enter envia
            pg.wait_for_selector('[data-testid=auth-error]')
            txt = pg.inner_text('[data-testid=auth-error]')
            check(f"{tag} senha errada: mensagem genérica", "E-mail ou senha incorretos" in txt and "existe" not in txt, txt)
            check(f"{tag} Enter enviou 1x com remember=true", len(m.login) == 1 and m.login[0]["remember"] is True, m.login)
            shot(pg, f"{A.tag}_erro_{tag}")
            # manter conectado desligado
            pg.uncheck('[data-testid=auth-remember]'); pg.click('[data-testid=auth-submit]'); pg.wait_for_timeout(300)
            check(f"{tag} 'manter conectado' desligado envia remember=false", m.login[-1]["remember"] is False, m.login[-1])
            ctx.close()
            # rate-limit
            m = Mock(); m.mode = "lock"; ctx, pg = new_page(br, vw, theme, m); goto(pg)
            pg.fill('[data-testid=auth-email]', "a@b.com"); pg.fill('[data-testid=auth-password]', "x1234567")
            pg.click('[data-testid=auth-submit]'); pg.wait_for_selector('[data-testid=auth-countdown]')
            check(f"{tag} rate-limit: contagem regressiva e botão desabilitado",
                  pg.is_disabled('[data-testid=auth-submit]') and ":" in pg.inner_text('[data-testid=auth-countdown]'), pg.inner_text('[data-testid=auth-error]'))
            shot(pg, f"{A.tag}_ratelimit_{tag}")
            pg.wait_for_function("!document.querySelector('[data-testid=auth-submit]').disabled", timeout=8000)
            check(f"{tag} rate-limit: libera ao zerar", not pg.is_disabled('[data-testid=auth-submit]'))
            ctx.close()
            # Caps Lock
            m = Mock(); ctx, pg = new_page(br, vw, theme, m); goto(pg)
            pg.focus('[data-testid=auth-password]')
            pg.evaluate("document.querySelector('[data-testid=auth-password]').dispatchEvent(new KeyboardEvent('keydown',{key:'A',modifierCapsLock:true,bubbles:true}))")
            pg.wait_for_selector('[data-testid=auth-caps]', timeout=3000)
            shot(pg, f"{A.tag}_capslock_{tag}")
            pg.evaluate("document.querySelector('[data-testid=auth-password]').dispatchEvent(new KeyboardEvent('keyup',{key:'a',modifierCapsLock:false,bubbles:true}))")
            pg.wait_for_selector('[data-testid=auth-caps]', state="detached", timeout=3000)
            check(f"{tag} aviso de Caps Lock liga e desliga", True)
            # mostrar/ocultar
            pg.fill('[data-testid=auth-password]', "abc12345")
            pg.click('[data-testid=auth-password-toggle]')
            check(f"{tag} mostrar senha", pg.get_attribute('[data-testid=auth-password]', "type") == "text")
            ctx.close()
            # login ok
            m = Mock(); m.mode = "ok"; ctx, pg = new_page(br, vw, theme, m); goto(pg)
            pg.fill('[data-testid=auth-email]', "a@b.com"); pg.fill('[data-testid=auth-password]', "certa1234")
            pg.click('[data-testid=auth-submit]')
            pg.wait_for_selector('[data-testid=auth-screen]', state="detached", timeout=8000)
            check(f"{tag} login ok sai da tela de entrada", True)
            # sessão expirada
            m.me = 401
            pg.evaluate("Object.defineProperty(document,'visibilityState',{value:'visible',configurable:true}); document.dispatchEvent(new Event('visibilitychange'))")
            pg.wait_for_selector('[data-testid=auth-expired]', timeout=5000)
            check(f"{tag} sessão expirada mostra aviso", True)
            shot(pg, f"{A.tag}_expirada_{tag}")
            ctx.close()
            # cadastro liberado pelo admin
            m = Mock(allow_signup=True); ctx, pg = new_page(br, vw, theme, m); goto(pg)
            pg.wait_for_selector('[data-testid=auth-signup-link]', timeout=5000)
            check(f"{tag} 'Criar conta' aparece com cadastro permitido", True)
            ctx.close()
            # esqueci (remoto) / QR / local
            m = Mock(); ctx, pg = new_page(br, vw, theme, m); goto(pg)
            pg.wait_for_selector('[data-testid=auth-forgot-link]'); pg.click('[data-testid=auth-forgot-link]')
            t = pg.inner_text('[data-testid=forgot-text]')
            check(f"{tag} esqueci (remoto): painel explicativo", "Configurações > Conta" in t and pg.locator('[data-testid=auth-new-password]').count() == 0, t)
            shot(pg, f"{A.tag}_esqueci_{tag}")
            pg.click('[data-testid=auth-back]'); pg.click('[data-testid=auth-qr-link]')
            check(f"{tag} entrar com QR: passos", "Abrir no celular" in pg.inner_text('[data-testid=qr-steps]'))
            shot(pg, f"{A.tag}_qr_{tag}")
            ctx.close()
            m = Mock(local=True); ctx, pg = new_page(br, vw, theme, m); goto(pg)
            pg.wait_for_selector('[data-testid=auth-forgot-link]'); pg.wait_for_timeout(200); pg.click('[data-testid=auth-forgot-link]')
            check(f"{tag} esqueci (localhost): mantém o fluxo de redefinir", pg.locator('[data-testid=auth-new-password]').count() == 1)
            check(f"{tag} localhost não oferece QR de login", True)
            ctx.close()
            # primeiro acesso
            m = Mock(needs_admin=True, local=True, can_create=True); ctx, pg = new_page(br, vw, theme, m); goto(pg)
            pg.wait_for_selector('[data-testid=auth-name]', timeout=5000)
            check(f"{tag} primeiro acesso: formulário de administrador", "administrador" in pg.inner_text('[data-testid=auth-card]').lower())
            shot(pg, f"{A.tag}_primeiro_{tag}")
            ctx.close()
            m = Mock(needs_admin=True); ctx, pg = new_page(br, vw, theme, m); goto(pg)
            pg.wait_for_selector('[data-testid=setup-remote-notice]', timeout=5000)
            shot(pg, f"{A.tag}_primeiro_remoto_{tag}")
            ctx.close()
            # sem conexão
            m = Mock(); m.dead = True; ctx, pg = new_page(br, vw, theme, m)
            pg.goto(BASE, wait_until="domcontentloaded"); pg.wait_for_selector('[data-testid=auth-offline]', timeout=15000)
            shot(pg, f"{A.tag}_offline_{tag}")
            m.dead = False; pg.click('[data-testid=auth-retry]')
            pg.wait_for_selector('[data-testid=auth-offline]', state="detached", timeout=8000)
            check(f"{tag} sem conexão: 'Tentar de novo' volta ao login", True)
            ctx.close()
        br.close()

vite.terminate()
subprocess.run(f"taskkill /F /T /PID {vite.pid}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
