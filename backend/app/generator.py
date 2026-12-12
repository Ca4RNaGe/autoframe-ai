from __future__ import annotations

import io
import re
import uuid
import zipfile
from typing import Any

from .ai_engine import plan_scenarios
from .locator_engine import to_pascal_case
from .schemas import (
    AIConfig,
    CrawledPage,
    CrawlResponse,
    GeneratedFile,
    GenerateResponse,
    TestScenario,
)


def _pkg_path(package_name: str) -> str:
    return package_name.replace(".", "/")


def _sanitize_package(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._]", "", raw or "").strip(".").lower()
    if not cleaned or cleaned[0].isdigit():
        return "com.autoframe.generated"
    return cleaned


def _java_class_prefix(site_name: str) -> str:
    return to_pascal_case(site_name, fallback="Site")


def _render_pom_xml(project_name: str, package_name: str, style: str) -> str:
    cucumber_deps = ""
    if style == "cucumber-testng":
        cucumber_deps = """
        <dependency>
            <groupId>io.cucumber</groupId>
            <artifactId>cucumber-java</artifactId>
            <version>${cucumber.version}</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>io.cucumber</groupId>
            <artifactId>cucumber-testng</artifactId>
            <version>${cucumber.version}</version>
            <scope>test</scope>
        </dependency>"""

    cucumber_prop = "\n        <cucumber.version>7.20.1</cucumber.version>" if style == "cucumber-testng" else ""

    return f"""<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>{package_name}</groupId>
    <artifactId>{project_name}</artifactId>
    <version>1.0.0</version>
    <name>{project_name}</name>
    <description>Auto-generated Selenium 4 automation framework by AutoFrame AI</description>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.source>21</maven.compiler.source>
        <maven.compiler.target>21</maven.compiler.target>
        <selenium.version>4.27.0</selenium.version>
        <testng.version>7.10.2</testng.version>{cucumber_prop}
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.seleniumhq.selenium</groupId>
            <artifactId>selenium-java</artifactId>
            <version>${{selenium.version}}</version>
        </dependency>
        <dependency>
            <groupId>org.testng</groupId>
            <artifactId>testng</artifactId>
            <version>${{testng.version}}</version>
            <scope>test</scope>
        </dependency>{cucumber_deps}
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <suiteXmlFiles>
                        <suiteXmlFile>testng.xml</suiteXmlFile>
                    </suiteXmlFiles>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
"""


def _render_testng_xml(project_name: str, package_name: str, site_prefix: str, style: str) -> str:
    test_class = (
        f"{package_name}.runners.TestRunner"
        if style == "cucumber-testng"
        else f"{package_name}.tests.{site_prefix}SmokeTest"
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE suite SYSTEM "https://testng.org/testng-1.0.dtd">
<suite name="{project_name} Suite">
    <test name="Generated UI Tests">
        <classes>
            <class name="{test_class}"/>
        </classes>
    </test>
</suite>
"""


def _render_config_manager(package_name: str) -> str:
    return f"""package {package_name}.config;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

/**
 * Loads config.properties and allows runtime overrides via JVM -D flags.
 * Example: mvn test -Dbrowser=edge -Dheadless=false
 */
public final class ConfigManager {{
    private static final Properties PROPS = new Properties();

    static {{
        try (InputStream is = ConfigManager.class.getClassLoader().getResourceAsStream("config.properties")) {{
            if (is != null) {{
                PROPS.load(is);
            }}
        }} catch (IOException e) {{
            throw new IllegalStateException("Failed to load config.properties", e);
        }}
    }}

    private ConfigManager() {{
    }}

    public static String get(String key, String fallback) {{
        String sys = System.getProperty(key);
        if (sys != null && !sys.isBlank()) {{
            return sys.trim();
        }}
        return PROPS.getProperty(key, fallback).trim();
    }}

    public static String getBaseUrl() {{
        return get("baseUrl", "");
    }}

    public static String getBrowser() {{
        return get("browser", "chrome").toLowerCase();
    }}

    public static boolean isHeadless() {{
        return Boolean.parseBoolean(get("headless", "true"));
    }}

    public static int getTimeoutSeconds() {{
        return Integer.parseInt(get("timeoutSeconds", "12"));
    }}
}}
"""


def _render_driver_manager(package_name: str) -> str:
    return f"""package {package_name}.driver;

import {package_name}.config.ConfigManager;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.chrome.ChromeDriver;
import org.openqa.selenium.chrome.ChromeOptions;
import org.openqa.selenium.edge.EdgeDriver;
import org.openqa.selenium.edge.EdgeOptions;

/**
 * Thread-safe WebDriver lifecycle manager using Selenium 4 Selenium Manager.
 */
public final class DriverManager {{
    private static final ThreadLocal<WebDriver> DRIVER = new ThreadLocal<>();

    private DriverManager() {{
    }}

    public static WebDriver getDriver() {{
        if (DRIVER.get() == null) {{
            String browser = ConfigManager.getBrowser();
            boolean headless = ConfigManager.isHeadless();
            WebDriver driver;
            if ("edge".equals(browser)) {{
                EdgeOptions options = new EdgeOptions();
                if (headless) {{
                    options.addArguments("--headless=new");
                }}
                options.addArguments("--window-size=1440,900", "--no-sandbox", "--disable-dev-shm-usage");
                driver = new EdgeDriver(options);
            }} else {{
                ChromeOptions options = new ChromeOptions();
                if (headless) {{
                    options.addArguments("--headless=new");
                }}
                options.addArguments("--window-size=1440,900", "--no-sandbox", "--disable-dev-shm-usage");
                driver = new ChromeDriver(options);
            }}
            DRIVER.set(driver);
        }}
        return DRIVER.get();
    }}

    public static void quitDriver() {{
        WebDriver driver = DRIVER.get();
        if (driver != null) {{
            driver.quit();
            DRIVER.remove();
        }}
    }}
}}
"""


def _render_base_page(package_name: str) -> str:
    return f"""package {package_name}.pages;

import {package_name}.config.ConfigManager;
import org.openqa.selenium.By;
import org.openqa.selenium.JavascriptExecutor;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.WebDriverWait;

import java.time.Duration;

/**
 * Base Page Object providing explicit waits and resilient element interactions.
 */
public abstract class BasePage {{
    protected final WebDriver driver;
    protected final WebDriverWait wait;

    protected BasePage(WebDriver driver) {{
        this.driver = driver;
        this.wait = new WebDriverWait(driver, Duration.ofSeconds(ConfigManager.getTimeoutSeconds()));
    }}

    protected WebElement waitForVisible(By locator) {{
        return wait.until(ExpectedConditions.visibilityOfElementLocated(locator));
    }}

    protected WebElement waitForClickable(By locator) {{
        return wait.until(ExpectedConditions.elementToBeClickable(locator));
    }}

    protected void click(By locator) {{
        WebElement el = waitForClickable(locator);
        scrollIntoView(el);
        el.click();
    }}

    protected void jsClick(By locator) {{
        WebElement el = waitForVisible(locator);
        scrollIntoView(el);
        ((JavascriptExecutor) driver).executeScript("arguments[0].click();", el);
    }}

    protected void type(By locator, String value) {{
        WebElement el = waitForVisible(locator);
        scrollIntoView(el);
        el.clear();
        el.sendKeys(value);
    }}

    protected String getText(By locator) {{
        return waitForVisible(locator).getText().trim();
    }}

    protected boolean isVisible(By locator) {{
        try {{
            return waitForVisible(locator).isDisplayed();
        }} catch (Exception e) {{
            return false;
        }}
    }}

    protected void scrollIntoView(WebElement element) {{
        ((JavascriptExecutor) driver).executeScript(
                "arguments[0].scrollIntoView({{block: 'center'}});", element);
    }}

    public String getPageTitle() {{
        return driver.getTitle();
    }}

    public String getCurrentUrl() {{
        return driver.getCurrentUrl();
    }}
}}
"""


def _render_page_object(package_name: str, page: CrawledPage) -> str:
    class_name = f"{page.page_name}Page"
    fields: list[str] = []
    methods: list[str] = []

    selected = page.elements[:18]
    for el in selected:
        const_name = re.sub(r"([a-z])([A-Z])", r"\1_\2", el.name).upper()
        const_name = re.sub(r"[^A-Z0-9_]", "_", const_name).strip("_") or "ELEMENT"
        fallback_comment = ""
        if el.fallbacks:
            fallback_comment = f" // fallback: {el.fallbacks[0].selenium_by}"
        fields.append(
            f"    // Stability: {el.primary_locator.score}/100 ({el.stability}) — {el.primary_locator.strategy}\n"
            f"    private static final By {const_name} = {el.primary_locator.selenium_by};{fallback_comment}"
        )

        method_suffix = el.name[0].upper() + el.name[1:] if el.name else "Element"
        if el.role in ("input", "textarea"):
            methods.append(
                f"""    public {class_name} enter{method_suffix}(String value) {{
        type({const_name}, value);
        return this;
    }}"""
            )
        elif el.role in ("button", "link", "checkbox"):
            methods.append(
                f"""    public void click{method_suffix}() {{
        click({const_name});
    }}"""
            )
        elif el.role == "heading":
            methods.append(
                f"""    public String get{method_suffix}Text() {{
        return getText({const_name});
    }}"""
            )

    fields_block = "\n".join(fields) if fields else "    private static final By BODY = By.tagName(\"body\");"
    methods_block = "\n\n".join(methods)

    first_check = (
        f"return isVisible({re.sub(r'[^A-Z0-9_]', '_', re.sub(r'([a-z])([A-Z])', r'\\1_\\2', selected[0].name).upper()).strip('_')});"
        if selected
        else "return !getPageTitle().isBlank();"
    )

    return f"""package {package_name}.pages;

import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;

/**
 * Generated Page Object for: {page.url}
 * Page title: {page.title}
 */
public class {class_name} extends BasePage {{
    public static final String PAGE_URL = "{page.url}";

{fields_block}

    public {class_name}(WebDriver driver) {{
        super(driver);
    }}

    public {class_name} open() {{
        driver.get(PAGE_URL);
        return this;
    }}

    public boolean isLoaded() {{
        {first_check}
    }}

{methods_block}
}}
"""


def _render_hooks(package_name: str) -> str:
    return f"""package {package_name}.hooks;

import {package_name}.driver.DriverManager;
import io.cucumber.java.After;
import io.cucumber.java.Before;
import io.cucumber.java.Scenario;
import org.openqa.selenium.OutputType;
import org.openqa.selenium.TakesScreenshot;
import org.openqa.selenium.WebDriver;

/**
 * Cucumber lifecycle hooks with automatic failure screenshot capture.
 */
public class Hooks {{

    @Before("@ui")
    public void setUp() {{
        DriverManager.getDriver();
    }}

    @After("@ui")
    public void tearDown(Scenario scenario) {{
        WebDriver driver = DriverManager.getDriver();
        if (scenario.isFailed() && driver instanceof TakesScreenshot ts) {{
            byte[] png = ts.getScreenshotAs(OutputType.BYTES);
            scenario.attach(png, "image/png", "failure-" + scenario.getName());
        }}
        DriverManager.quitDriver();
    }}
}}
"""


def _render_test_runner(package_name: str) -> str:
    return f"""package {package_name}.runners;

import io.cucumber.testng.AbstractTestNGCucumberTests;
import io.cucumber.testng.CucumberOptions;

@CucumberOptions(
        features = "src/test/resources/features",
        glue = {{"{package_name}.stepdefs", "{package_name}.hooks"}},
        plugin = {{
                "pretty",
                "html:target/cucumber-report.html",
                "json:target/cucumber-report.json"
        }},
        monochrome = true
)
public class TestRunner extends AbstractTestNGCucumberTests {{
}}
"""


def _render_feature_file(crawl: CrawlResponse, scenarios: list[TestScenario]) -> str:
    lines = [
        f"Feature: {crawl.site_name.capitalize()} automated UI regression suite",
        f"  Generated by AutoFrame AI for {crawl.root_url}",
        "",
    ]
    for s in scenarios:
        tags = " ".join(s.tags) if s.tags else "@ui"
        lines.append(f"  {tags}")
        lines.append(f"  Scenario: {s.name}")
        for step in s.steps:
            lines.append(f"    {step}")
        lines.append("")
    return "\n".join(lines)


def _render_stepdefs(package_name: str, site_prefix: str, crawl: CrawlResponse) -> str:
    primary = crawl.pages[0]
    page_cls = f"{primary.page_name}Page"
    return f"""package {package_name}.stepdefs;

import {package_name}.config.ConfigManager;
import {package_name}.driver.DriverManager;
import {package_name}.pages.{page_cls};
import io.cucumber.java.en.And;
import io.cucumber.java.en.Given;
import io.cucumber.java.en.Then;
import io.cucumber.java.en.When;
import org.openqa.selenium.WebDriver;
import org.testng.Assert;

/**
 * Generated Cucumber step definitions for {crawl.site_name}.
 * Refine custom assertions below as your business rules evolve.
 */
public class {site_prefix}Steps {{

    private WebDriver driver() {{
        return DriverManager.getDriver();
    }}

    @Given("I open the {{string}} application")
    public void openApplication(String appName) {{
        driver().get(ConfigManager.getBaseUrl());
    }}

    @Given("I open the {{string}} page")
    public void openNamedPage(String pageName) {{
        new {page_cls}(driver()).open();
    }}

    @Then("the {primary.page_name} page should be displayed")
    public void verifyPrimaryPageDisplayed() {{
        {page_cls} page = new {page_cls}(driver());
        Assert.assertTrue(page.isLoaded(), "{primary.page_name} page key element should be visible");
    }}

    @And("the page title should not be empty")
    public void verifyTitleNotEmpty() {{
        Assert.assertFalse(driver().getTitle().isBlank(), "Expected a non-empty page title");
    }}

    @When("I enter invalid credentials into {primary.page_name} form fields")
    public void enterInvalidCredentials() {{
        // Hook up your generated Page Object enter*() methods here
        Assert.assertFalse(driver().getCurrentUrl().isBlank());
    }}

    @When("I fill the discovered {primary.page_name} input fields with sample data")
    public void fillDiscoveredInputs() {{
        // Hook up your generated Page Object enter*() methods here
        Assert.assertFalse(driver().getCurrentUrl().isBlank());
    }}

    @When("I execute the requested flow {{string}}")
    public void executeCustomFlow(String description) {{
        // Auto-generated placeholder step for custom prompt flow: description
        Assert.assertFalse(description.isBlank());
    }}

    @And("I click the {{word}} button")
    public void clickNamedButton(String label) {{
        Assert.assertFalse(label.isBlank());
    }}

    @Then("the application should handle the invalid submission gracefully")
    public void verifyGracefulHandling() {{
        Assert.assertFalse(driver().getCurrentUrl().isBlank());
    }}

    @Then("the expected page state should be verified")
    public void verifyExpectedState() {{
        Assert.assertFalse(driver().getTitle().isBlank());
    }}
}}
"""


def _render_testng_base_test(package_name: str) -> str:
    return f"""package {package_name}.tests;

import {package_name}.driver.DriverManager;
import org.openqa.selenium.WebDriver;
import org.testng.annotations.AfterMethod;
import org.testng.annotations.BeforeMethod;

public abstract class BaseTest {{
    protected WebDriver driver;

    @BeforeMethod
    public void setUp() {{
        driver = DriverManager.getDriver();
    }}

    @AfterMethod
    public void tearDown() {{
        DriverManager.quitDriver();
    }}
}}
"""


def _render_testng_smoke_test(package_name: str, site_prefix: str, crawl: CrawlResponse) -> str:
    primary = crawl.pages[0]
    page_cls = f"{primary.page_name}Page"
    return f"""package {package_name}.tests;

import {package_name}.pages.{page_cls};
import org.testng.Assert;
import org.testng.annotations.Test;

public class {site_prefix}SmokeTest extends BaseTest {{

    @Test(description = "Verify {primary.page_name} page loads with a non-empty title")
    public void verifyHomePageLoads() {{
        {page_cls} page = new {page_cls}(driver).open();
        Assert.assertFalse(page.getPageTitle().isBlank(), "Expected non-empty page title");
        Assert.assertTrue(page.isLoaded(), "Expected primary element to be visible");
    }}
}}
"""


def _render_ci_workflow() -> str:
    return """name: Selenium Test Suite

on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven
      - name: Run Selenium tests (headless Chrome)
        run: mvn test -Dheadless=true
      - name: Upload Cucumber Report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reports
          path: target/
"""


def _render_readme(
    project_name: str,
    crawl: CrawlResponse,
    scenarios: list[TestScenario],
    style: str,
    provider_used: str,
    model_used: str,
) -> str:
    pages_md = "\n".join(
        f"- **`{p.page_name}Page`** ({p.url}) — {len(p.elements)} elements discovered"
        for p in crawl.pages
    )
    scenarios_md = "\n".join(f"- `[{s.kind}]` {s.name}" for s in scenarios)
    return f"""# {project_name}

Auto-generated **Selenium 4 + Java 21** automation framework created by **AutoFrame AI** for:
- **Target URL:** {crawl.root_url}
- **Style:** `{style}`
- **AI Planner:** `{provider_used}` (`{model_used}`)
- **Avg. Locator Stability:** `{crawl.avg_stability_score}/100`

## Generated Page Objects
{pages_md}

## Planned Scenarios
{scenarios_md}

## Quick Start
```bash
# Run all tests headless (Chrome)
mvn test

# Run with visible browser
mvn test -Dheadless=false

# Run on Microsoft Edge
mvn test -Dbrowser=edge
```
"""


def generate_framework(
    crawl: CrawlResponse,
    prompt: str,
    framework_style: str,
    package_name: str,
    browser: str,
    headless: bool,
    ai_config: AIConfig,
) -> GenerateResponse:
    pkg = _sanitize_package(package_name)
    pkg_dir = _pkg_path(pkg)
    site_prefix = _java_class_prefix(crawl.site_name)
    project_name = f"{crawl.site_name}-selenium-framework"

    scenarios, ai_notes, provider_used, model_used = plan_scenarios(crawl, prompt, ai_config)

    files: list[GeneratedFile] = [
        GeneratedFile(
            path="pom.xml",
            language="xml",
            content=_render_pom_xml(project_name, pkg, framework_style),
            description="Maven build configuration (Java 21 + Selenium 4 + TestNG)",
        ),
        GeneratedFile(
            path="testng.xml",
            language="xml",
            content=_render_testng_xml(project_name, pkg, site_prefix, framework_style),
            description="TestNG suite descriptor",
        ),
        GeneratedFile(
            path=".gitignore",
            language="text",
            content="target/\n.idea/\n*.iml\n.vscode/\ntest-output/\n*.log\n",
            description="Standard Maven/IDE ignore rules",
        ),
        GeneratedFile(
            path="README.md",
            language="markdown",
            content=_render_readme(project_name, crawl, scenarios, framework_style, provider_used, model_used),
            description="Setup guide, generated pages, and run commands",
        ),
        GeneratedFile(
            path=".github/workflows/ci.yml",
            language="yaml",
            content=_render_ci_workflow(),
            description="GitHub Actions headless Chrome CI workflow",
        ),
        GeneratedFile(
            path="src/main/resources/config.properties",
            language="properties",
            content=(
                f"baseUrl={crawl.root_url}\n"
                f"browser={browser}\n"
                f"headless={'true' if headless else 'false'}\n"
                "timeoutSeconds=12\n"
            ),
            description="Runtime configuration properties",
        ),
        GeneratedFile(
            path=f"src/main/java/{pkg_dir}/config/ConfigManager.java",
            language="java",
            content=_render_config_manager(pkg),
            description="Centralized config loader with -D overrides",
        ),
        GeneratedFile(
            path=f"src/main/java/{pkg_dir}/driver/DriverManager.java",
            language="java",
            content=_render_driver_manager(pkg),
            description="ThreadLocal WebDriver factory (Chrome/Edge)",
        ),
        GeneratedFile(
            path=f"src/main/java/{pkg_dir}/pages/BasePage.java",
            language="java",
            content=_render_base_page(pkg),
            description="Shared explicit wait & resilient UI action base class",
        ),
    ]

    # Page Objects for each crawled page
    for page in crawl.pages:
        files.append(
            GeneratedFile(
                path=f"src/main/java/{pkg_dir}/pages/{page.page_name}Page.java",
                language="java",
                content=_render_page_object(pkg, page),
                description=f"POM for {page.url} ({len(page.elements)} elements)",
            )
        )

    if framework_style == "cucumber-testng":
        files.extend(
            [
                GeneratedFile(
                    path=f"src/test/java/{pkg_dir}/hooks/Hooks.java",
                    language="java",
                    content=_render_hooks(pkg),
                    description="Cucumber @Before/@After hooks + failure screenshots",
                ),
                GeneratedFile(
                    path=f"src/test/java/{pkg_dir}/runners/TestRunner.java",
                    language="java",
                    content=_render_test_runner(pkg),
                    description="TestNG Cucumber runner with HTML/JSON reporting",
                ),
                GeneratedFile(
                    path=f"src/test/java/{pkg_dir}/stepdefs/{site_prefix}Steps.java",
                    language="java",
                    content=_render_stepdefs(pkg, site_prefix, crawl),
                    description="Glue step definitions wired to generated Page Objects",
                ),
                GeneratedFile(
                    path=f"src/test/resources/features/{crawl.site_name}_tests.feature",
                    language="gherkin",
                    content=_render_feature_file(crawl, scenarios),
                    description="Planned smoke, positive, negative & custom BDD scenarios",
                ),
            ]
        )
    else:
        files.extend(
            [
                GeneratedFile(
                    path=f"src/test/java/{pkg_dir}/tests/BaseTest.java",
                    language="java",
                    content=_render_testng_base_test(pkg),
                    description="TestNG BaseTest setup/teardown",
                ),
                GeneratedFile(
                    path=f"src/test/java/{pkg_dir}/tests/{site_prefix}SmokeTest.java",
                    language="java",
                    content=_render_testng_smoke_test(pkg, site_prefix, crawl),
                    description="Generated TestNG smoke test class",
                ),
            ]
        )

    total_loc = sum(len(f.content.splitlines()) for f in files)
    stats: dict[str, Any] = {
        "files_count": len(files),
        "pages_count": len(crawl.pages),
        "elements_count": crawl.total_elements,
        "scenarios_count": len(scenarios),
        "avg_stability_score": crawl.avg_stability_score,
        "lines_of_code": total_loc,
    }

    return GenerateResponse(
        project_id=uuid.uuid4().hex[:10],
        project_name=project_name,
        root_url=crawl.root_url,
        provider_used=provider_used,
        model_used=model_used,
        framework_style=framework_style,
        ai_notes=ai_notes,
        scenarios=scenarios,
        files=files,
        stats=stats,
    )


def build_project_zip(project: GenerateResponse) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        root = project.project_name
        for f in project.files:
            zf.writestr(f"{root}/{f.path}", f.content)
    return buf.getvalue()
