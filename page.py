import time

class Page:
    def __init__(self, page_number: int):
        self.page_number = page_number
        self.modified = False
        self.access_time = time.time()
        self.bitmap = bytearray()
        self.data = bytearray()