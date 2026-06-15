#logging_config.py
import logging

logging.basicConfig(level=logging.WARNING)
log = logging.getLogger("scraper")
log.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter("%(message)s"))
log.addHandler(handler)
log.propagate = False