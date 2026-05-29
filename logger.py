from PySide6.QtCore import QObject, Signal


class Logger(QObject):
    new_log = Signal(str)

    def log(self, text):
        self.new_log.emit(text)


logger = Logger()