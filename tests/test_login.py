"""
Login tests driven by natural language instructions via MCP + Claude.

Each test describes WHAT to do in plain English. The MCPAgent uses Claude
to figure out which MCP tools to call and executes them on the device.
"""

import pytest


@pytest.mark.asyncio
class TestLogin:
    """Login tests driven by natural language."""

    async def test_valid_credentials(self, mcp):
        await mcp.execute(
            "Clear the email field, then type 'test@example.com' into the email field. "
            "Clear the password field, then type 'password123' into the password field. "
            "Hide the keyboard and tap the login button. Wait 2 seconds for the screen to transition."
        )
        await mcp.verify(
            "The user should now be on the Home screen. "
            "There should be a welcome_text element and a logout_button visible."
        )

    async def test_invalid_credentials(self, mcp):
        await mcp.execute(
            "Clear the email field and type 'wrong@example.com'. "
            "Clear the password field and type 'wrongpass'. "
            "Hide the keyboard and tap the login button. Wait 1 second."
        )
        await mcp.verify(
            "The app should still be on the login screen (login_button visible). "
            "An error message saying 'Incorrect email or password' should be displayed."
        )

    async def test_empty_email(self, mcp):
        await mcp.execute(
            "Clear the email field so it is empty. "
            "Clear the password field and type 'password123'. "
            "Hide the keyboard and tap the login button. Wait 1 second."
        )
        await mcp.verify(
            "The app should still be on the login screen. "
            "A validation message saying 'Please enter your email' should be visible."
        )
