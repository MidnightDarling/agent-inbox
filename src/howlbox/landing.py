"""Where an address on the web leads.

GitHub's address for the newest release leads on to that release, and the address it ends at names its version. So the
way is enough: no page is fetched. A request says nothing about whoever asks, takes no cookie and brings none back.

macOS has a way of its own (system_macos.py), through its own networking.
"""

# Seconds until an address that does not answer is given up.
PATIENCE = 15
# What a request says of whoever asks. Left to themselves, the libraries would name their own version, the program's
# version, the system's and the user's language.
SAID = {"User-Agent": "Howlbox", "Accept-Language": "en", "Accept": "text/html"}


def leads_to(address):
    """The address where `address` ends. An error the server answers with is an answer too; no answer is an OSError."""
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    try:
        with urlopen(Request(address, headers=SAID, method="HEAD"), timeout=PATIENCE) as answer:
            return answer.geturl()
    except HTTPError as error:
        with error:
            return error.geturl()
