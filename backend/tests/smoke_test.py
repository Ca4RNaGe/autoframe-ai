import io
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from app.crawler import extract_elements_from_html
from app.main import app
from app.schemas import CrawledPage, CrawlResponse
from app.storage import store


def run_smoke() -> None:
    html = """
    <html>
      <head><title>Demo Shop Login</title></head>
      <body>
        <h1>Sign In</h1>
        <form>
          <label for="user">Username</label>
          <input id="user" name="username" data-testid="login-user" type="text" placeholder="Enter username" required />
          <input id="pass" name="password" type="password" placeholder="Password" required />
          <button id="login-btn" type="submit">Login</button>
        </form>
        <a href="/forgot">Forgot Password</a>
      </body>
    </html>
    """

    title, els, links, forms = extract_elements_from_html(
        html, "Login", "https://demo.example.com/login"
    )
    assert len(els) >= 5, f"Expected >=5 elements, got {len(els)}"

    crawl = CrawlResponse(
        crawl_id="smoke123",
        root_url="https://demo.example.com/login",
        site_name="demo",
        pages=[
            CrawledPage(
                url="https://demo.example.com/login",
                title=title,
                page_name="Login",
                elements=els,
                links=links,
                forms_count=forms,
                raw_html=html,
            )
        ],
        total_elements=len(els),
        avg_stability_score=round(sum(e.primary_locator.score for e in els) / len(els)),
    )
    store.save_crawl(crawl)

    client = TestClient(app)
    health = client.get("/api/health")
    assert health.status_code == 200, health.text

    gen = client.post(
        "/api/generate",
        json={
            "crawl_id": "smoke123",
            "prompt": "Verify login error message",
            "framework_style": "cucumber-testng",
        },
    )
    assert gen.status_code == 200, gen.text
    data = gen.json()
    print(
        f"Generated: {data['stats']['files_count']} files, "
        f"{data['stats']['scenarios_count']} scenarios, "
        f"{data['stats']['lines_of_code']} LOC"
    )

    zresp = client.get(f"/api/projects/{data['project_id']}/export")
    assert zresp.status_code == 200, zresp.text
    zf = zipfile.ZipFile(io.BytesIO(zresp.content))
    names = zf.namelist()
    print(f"ZIP entries: {len(names)}")
    assert any(n.endswith("LoginPage.java") for n in names)
    assert any(n.endswith("pom.xml") for n in names)
    assert any(n.endswith("TestRunner.java") for n in names)
    assert any(n.endswith(".feature") for n in names)

    # Verify self-healing catches renamed ID
    drifted = html.replace('id="pass"', 'id="pass_v2"')
    heal = client.post("/api/heal", json={"crawl_id": "smoke123", "new_html": drifted})
    assert heal.status_code == 200, heal.text
    hdata = heal.json()
    print(
        f"Heal: checked={hdata['total_checked']}, "
        f"healthy={hdata['healthy_count']}, "
        f"healed={hdata['healed_count']}, "
        f"broken={hdata['broken_count']}"
    )
    assert hdata["healed_count"] >= 1, f"Expected >=1 healed locator, got {hdata}"
    print("ALL SMOKE CHECKS PASSED")


if __name__ == "__main__":
    run_smoke()
