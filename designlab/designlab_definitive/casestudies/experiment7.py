"""Numbers for case studies 8 (SRE agent), 19 (document processing) and 20 (agentic SDLC), Chapter 29 sections
29.23 to 29.29."""
import json
from . import sre, docproc, sdlc

def main():
    print(json.dumps({"cs08_sre": sre.experiment(), "cs19_docproc": docproc.experiment(), "cs20_sdlc": sdlc.experiment()}, indent=1))

if __name__ == "__main__":
    main()
