"""Numbers for case studies 3 (coding agent), 4 (deep research), 5 (voice), 6 (browser and computer use) and
18 (CRM agent), Chapter 28 sections 28.9 to 28.18."""
import json
from . import coding, research, voice, browser, crm

def main():
    print(json.dumps({"cs03_coding": coding.experiment(), "cs04_research": research.experiment(), "cs05_voice": voice.experiment(),
                      "cs06_browser": browser.experiment(), "cs18_crm": crm.experiment()}, indent=1))

if __name__ == "__main__":
    main()
