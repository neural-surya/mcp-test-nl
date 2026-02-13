# mcp-test-nl
## Mobile Testing with Natural Language via MCP

Write mobile tests in plain English. An LLM agent (Claude) interprets your instructions and executes the right MCP tool calls on the device.

```python
# MCP test — natural language
async def test_valid_credentials(self, mcp):
    await mcp.execute(
        "Clear the email field, then type 'test@example.com'. "
        "Clear the password field, then type 'password123'. "
        "Hide the keyboard and tap the login button."
    )
    await mcp.verify(
        "The user should be on the Home screen with a welcome message "
        "and a logout button visible."
    )
```

Compare with the same test written in plain Appium:

```python
# Non-MCP test — explicit Appium API calls
def test_valid_credentials(self, driver):
    email = driver.find_element(AppiumBy.ID, "com.testlogin:id/email_input")
    email.clear()
    email.send_keys("test@example.com")

    password = driver.find_element(AppiumBy.ID, "com.testlogin:id/password_input")
    password.clear()
    password.send_keys("password123")

    driver.hide_keyboard()
    driver.find_element(AppiumBy.ID, "com.testlogin:id/login_button").click()

    time.sleep(2)

    assert driver.find_element(AppiumBy.ID, "com.testlogin:id/welcome_text").is_displayed()
    assert driver.find_element(AppiumBy.ID, "com.testlogin:id/logout_button").is_displayed()
```

---

## Project Structure

```
mcp-test-nl/
├── README.md
├── .env.example              # Environment variable template
├── requirements.txt          # Python dependencies
├── pytest.ini                # Pytest configuration
├── test_app/                 # Android test APK + source
│   └── test-login-app.apk
└── tests/
    ├── __init__.py
    ├── conftest.py           # Registers the mcp fixture
    ├── mcp_fixtures.py       # MCPAgent (execute + verify) + transport config
    ├── test_login.py         # MCP natural language tests
    └── non_mcp/              # Plain Appium tests (for comparison)
        ├── __init__.py
        ├── conftest.py       # Appium driver fixture
        └── test_login_appium.py
```

---

## How MCP Agentic Tests Work

```
Test: "Login with email test@example.com and password password123"
  │
  ▼
MCPAgent.execute(instruction)
  │
  ├─ Discovers available tools from the MCP server (list_tools)
  ├─ Sends instruction + tool definitions to Claude API
  │     │
  │     ▼
  │   Claude decides: call clear_text(), type_text(), tap(), etc.
  │     │
  │     ▼
  ├─ Executes those tool calls on the device via MCP
  ├─ Feeds results back to Claude (agentic loop)
  └─ Repeats until Claude completes all steps
  │
  ▼
MCPAgent.verify(assertion)
  │
  ├─ Claude calls get_page_source() via MCP
  ├─ Inspects the screen state
  └─ Returns PASS or raises AssertionError with FAIL reason
```

The test code knows nothing about the underlying tools. It works with **any MCP server** — Appium, Slack, GitHub, or anything else that exposes tools via MCP.

---

## Setup

### Prerequisites

- Python 3.10+
- Appium server running on localhost:4723
- Android emulator or device with the test app installed
- An MCP server (local or remote)

### Install

```bash
cd mcp-test-nl

python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

### Configure

```bash
cp .env.example .env
# Edit .env with your values
```

---

## Running Tests

### MCP tests only (excludes non-MCP)

```bash
ANTHROPIC_API_KEY=sk-ant-... \
MCP_SERVER_DIR=/path/to/appium_mcp_server \
pytest tests/test_login.py -v -s
```

### Non-MCP tests only (plain Appium, no API key needed)

```bash
pytest tests/non_mcp/ -v -s
```

### All tests

```bash
ANTHROPIC_API_KEY=sk-ant-... \
MCP_SERVER_DIR=/path/to/appium_mcp_server \
pytest -v -s
```

---

## MCP Transport: stdio vs SSE

The MCP fixture supports two transport modes. This determines **how the test connects to the MCP server**.

### stdio — Local MCP Server

The fixture launches the MCP server as a **local subprocess** and communicates via stdin/stdout. The server code must be on your machine.

```bash
ANTHROPIC_API_KEY=sk-ant-... \
MCP_TRANSPORT=stdio \
MCP_SERVER_DIR=/path/to/appium_mcp_server \
pytest tests/test_login.py -v -s
```

`MCP_TRANSPORT=stdio` is the default, so you can omit it:

```bash
ANTHROPIC_API_KEY=sk-ant-... \
MCP_SERVER_DIR=/path/to/appium_mcp_server \
pytest tests/test_login.py -v -s
```

**stdio env vars:**

| Variable | Default | Description |
|----------|---------|-------------|
| `MCP_SERVER_DIR` | (required) | Root directory of the MCP server project |
| `MCP_SERVER_SCRIPT` | `server.py` | Server script relative to `MCP_SERVER_DIR` |
| `MCP_SERVER_PYTHON` | `.venv/bin/python` | Python binary relative to `MCP_SERVER_DIR` |

### SSE — Remote MCP Server

The fixture connects to an **already-running MCP server** over HTTP using Server-Sent Events. No server code needed locally — just the URL.

```bash
ANTHROPIC_API_KEY=sk-ant-... \
MCP_TRANSPORT=sse \
MCP_SERVER_URL=http://your-server.com/sse \
pytest tests/test_login.py -v -s
```

**SSE env vars:**

| Variable | Default | Description |
|----------|---------|-------------|
| `MCP_SERVER_URL` | (required) | Full URL of the SSE endpoint |

**SSE examples for different scenarios:**

```bash
# MCP server on a colleague's machine
MCP_SERVER_URL=http://192.168.1.50:8000/sse

# MCP server deployed on cloud
MCP_SERVER_URL=https://mcp.your-company.com/sse

# MCP server running in Docker locally
MCP_SERVER_URL=http://localhost:8000/sse
```

### When to use which

| | stdio | SSE |
|---|---|---|
| MCP server is on your machine | Yes | - |
| MCP server is hosted remotely | - | Yes |
| MCP server runs in Docker/cloud | - | Yes |
| Requires server source code locally | Yes | No |
| How it connects | Launches subprocess | HTTP to running server |

---

## MCPAgent API

The `mcp` fixture yields an `MCPAgent` with two methods:

### `await mcp.execute(instruction: str) -> str`

Executes a natural language instruction on the device.

- Claude receives the instruction along with the MCP server's available tools
- It decides which tools to call (and in what order) via an agentic loop
- Returns a text summary of what was done

```python
await mcp.execute("Type 'hello' into the search bar and tap the search button")
```

### `await mcp.verify(assertion: str) -> None`

Verifies a condition on the current screen state.

- Claude inspects the device screen using MCP tools
- Raises `AssertionError` with a FAIL reason if the condition is not met

```python
await mcp.verify("Search results should be displayed with at least one item")
```

---

## MCP vs Non-MCP: Side-by-Side Comparison

### The test code

**MCP (natural language)** — `tests/test_login.py`
```python
async def test_valid_credentials(self, mcp):
    await mcp.execute(
        "Clear the email field, then type 'test@example.com'. "
        "Clear the password field, then type 'password123'. "
        "Hide the keyboard and tap the login button."
    )
    await mcp.verify(
        "The user should be on the Home screen with a welcome message "
        "and a logout button visible."
    )
```

**Non-MCP (plain Appium)** — `tests/non_mcp/test_login_appium.py`
```python
def test_valid_credentials(self, driver):
    email = driver.find_element(AppiumBy.ID, "com.testlogin:id/email_input")
    email.clear()
    email.send_keys("test@example.com")

    password = driver.find_element(AppiumBy.ID, "com.testlogin:id/password_input")
    password.clear()
    password.send_keys("password123")

    driver.hide_keyboard()
    driver.find_element(AppiumBy.ID, "com.testlogin:id/login_button").click()

    time.sleep(2)

    assert driver.find_element(AppiumBy.ID, "com.testlogin:id/welcome_text").is_displayed()
    assert driver.find_element(AppiumBy.ID, "com.testlogin:id/logout_button").is_displayed()
```

### The differences

| | MCP (Natural Language) | Non-MCP (Plain Appium) |
|---|---|---|
| **Test code** | Plain English instructions | Element IDs, Appium API calls |
| **Lines of code** | 2 calls (execute + verify) | 12+ lines per test |
| **Element locators** | None in test code | Hardcoded everywhere |
| **Readability** | Anyone can read and write | Requires Appium knowledge |
| **When UI changes** | Instructions usually still work | Must update every broken locator |
| **Who decides the steps** | Claude (LLM) at runtime | Developer at write time |
| **Dependencies** | MCP server + Anthropic API | Appium only |
| **Execution speed** | Slower (LLM round-trips) | Faster (direct calls) |
| **Cost** | API usage per test run | Free |
| **Determinism** | LLM may vary approach | Exactly the same every time |

### When to use which

- **MCP tests** — when you want fast test authoring, readable tests, and resilience to UI changes. Best for end-to-end flows where the "what" matters more than the "how".
- **Non-MCP tests** — when you need speed, determinism, zero API cost, or precise control over exact interactions. Best for regression suites that run frequently in CI.

---

## Writing New Tests

### MCP test

Create a file in `tests/`, e.g. `tests/test_signup.py`:

```python
import pytest

@pytest.mark.asyncio
class TestSignup:

    async def test_successful_signup(self, mcp):
        await mcp.execute(
            "Tap the 'Sign Up' link on the login screen. "
            "Fill in 'John' for first name, 'Doe' for last name, "
            "'john@example.com' for email, and 'SecurePass1!' for password. "
            "Tap the Sign Up button."
        )
        await mcp.verify("A success message or welcome screen should be displayed.")
```

### Non-MCP test

Create a file in `tests/non_mcp/`:

```python
from appium.webdriver.common.appiumby import AppiumBy

class TestSignup:

    def test_successful_signup(self, driver):
        driver.find_element(AppiumBy.ID, "com.testlogin:id/signup_link").click()
        driver.find_element(AppiumBy.ID, "com.testlogin:id/first_name").send_keys("John")
        driver.find_element(AppiumBy.ID, "com.testlogin:id/last_name").send_keys("Doe")
        driver.find_element(AppiumBy.ID, "com.testlogin:id/email").send_keys("john@example.com")
        driver.find_element(AppiumBy.ID, "com.testlogin:id/password").send_keys("SecurePass1!")
        driver.find_element(AppiumBy.ID, "com.testlogin:id/signup_button").click()
        assert driver.find_element(AppiumBy.ID, "com.testlogin:id/success_msg").is_displayed()
```

---

## Configuration Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | (required for MCP tests) | Anthropic API key for Claude |
| `MCP_TRANSPORT` | `stdio` | Transport type: `stdio` or `sse` |
| `MCP_SERVER_DIR` | (required for stdio) | Root directory of the local MCP server |
| `MCP_SERVER_SCRIPT` | `server.py` | Server script relative to `MCP_SERVER_DIR` |
| `MCP_SERVER_PYTHON` | `.venv/bin/python` | Python binary relative to `MCP_SERVER_DIR` |
| `MCP_SERVER_URL` | (required for sse) | SSE endpoint URL for remote servers |
| `MCP_AGENT_MODEL` | `claude-sonnet-4-5-20250929` | Claude model used by the agent |
| `MCP_AGENT_MAX_TURNS` | `15` | Max tool-call rounds per execute/verify call |

---

## Resources

- [MCP Specification](https://modelcontextprotocol.io/)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [Anthropic API](https://docs.anthropic.com/)
- [Appium](https://appium.io/docs/)
