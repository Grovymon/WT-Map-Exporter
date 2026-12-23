from datetime import datetime
import tempfile
from pathlib import Path


class Journal:
    def __init__(self, settings, root):
        self.stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.warnings = 0
        folder = root/'wtme_logs' if root.is_dir() else Path(tempfile.gettempdir())/'wtme_logs'
        try:
            folder.mkdir(exist_ok=True)
            self.path = folder/(self.stamp+'.log')
            self.path.touch(exist_ok=False)
        except OSError:
            self.path = Path(tempfile.gettempdir())/('wtme_'+self.stamp+'.log')
        settings.logfile = str(self.path)
        self.debug = settings.developer

    def __call__(self, message):
        if message.startswith("WARNING"):
            self.warnings += 1
        with self.path.open("a", encoding="utf-8") as file:
            print(datetime.now().isoformat(timespec="seconds"), message, file=file)
        if self.debug:
            print("WTME", message)
