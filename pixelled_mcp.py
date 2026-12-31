"""Local MCP stdio server. No tools for admin access, secrets or files."""
import os
import json
from mcp.server.fastmcp import FastMCP
from studio import Panel

mcp = FastMCP("Pixelled Studio")


def panel():
    return Panel(os.environ["PIXELLED_IP"], os.environ["PIXELLED_TOKEN"],
                 port=int(os.environ.get("PIXELLED_PORT", "80")))


def show(scene):
    if scene.get("brightness") is None:
        scene.pop("brightness", None)
    return panel().request("/api/scene", json.dumps(scene, ensure_ascii=False).encode())


@mcp.tool()
def panel_status() -> dict:
    """Get version, brightness limit, mode, measured fps, viper, parallel_mix, free memory and last error of the 32x16 panel."""
    return panel().request("/api/status")


@mcp.tool()
def panel_text(text: str, color: str = "40e9bb", font: str = "mini",
               scroll: bool = True, brightness: int | None = None, ms: int = 70) -> dict:
    """Show up to 80 chars. Use mini or classic and RRGGBB. Speed 16..500 ms per pixel.
    Use scrolling for long text. Static text must fit 32 px. No emoji.
    """
    return show(dict(mode="scroll" if scroll else "text", text=text, color=color,
                     font=font, brightness=brightness, ms=ms))


@mcp.tool()
def panel_art(rows: list[str], palette: dict[str, str], brightness: int | None = None) -> dict:
    """Draw pixel art. Up to 16 equal rows of <=32 chars, centered. Dot is black.
    Example rows [".R.R.", "RRRRR", ".RRR.", "..R.."], palette {"R":"ff3045"}.
    """
    if not 1 <= len(rows) <= 16 or not 1 <= len(rows[0]) <= 32:
        raise ValueError("Maximum 32 x 16")
    colors = {".":"000000"}
    for key, value in palette.items():
        if len(key)!=1 or key=="." or len(value)!=6 or any(c not in "0123456789abcdefABCDEF" for c in value):
            raise ValueError("One symbol per RRGGBB color, dot is reserved")
        colors[key] = value
    image = ["000000"]*512
    for y,row in enumerate(rows):
        if len(row) != len(rows[0]):
            raise ValueError("Unequal row lengths")
        for x,symbol in enumerate(row):
            image[((16-len(rows))//2 + y)*32 + (32-len(row))//2 + x] = colors[symbol]
    return show({"mode":"pixels", "rgb":"".join(image), "brightness":brightness})


@mcp.tool()
def panel_brightness(brightness: int) -> dict:
    """Set global brightness from 0 to panel_status.limit without restarting the current scene."""
    data = json.dumps({"brightness":brightness}).encode()
    return panel().request("/api/brightness", data)


@mcp.tool()
def panel_off() -> dict:
    """Clear the LEDs. The Pico and Wi-Fi stay online."""
    return show({"mode":"off"})


if __name__ == "__main__":
    mcp.run(transport="stdio")
