import ipaddress

import aiohttp
from bs4 import BeautifulSoup


def public_socket(info):
    import socket

    ip = ipaddress.ip_address(info[4][0])
    if not ip.is_global or ip.is_multicast or ip.is_reserved:
        raise ValueError("Public addresses required")
    return socket.socket(*info[:3])


async def fetch(url):
    if url.username or url.password or url.port not in (80, 443):
        raise ValueError("Invalid URL")
    connector = aiohttp.TCPConnector(socket_factory=public_socket)
    async with aiohttp.ClientSession(
        connector=connector,
        timeout=aiohttp.ClientTimeout(total=12),
        auto_decompress=False,
        headers={"Accept-Encoding": "identity"},
    ) as session:
        async with session.get(str(url), allow_redirects=False) as response:
            if response.status != 200 or response.content_type not in (
                "text/html",
                "text/plain",
            ):
                raise ValueError("Unsupported response")
            body = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                body.extend(chunk)
                if len(body) > 2000000:
                    raise ValueError("Page too large")
            soup = BeautifulSoup(bytes(body), "html.parser")
            return (soup.main or soup).get_text("\n", strip=True)[:30000]
