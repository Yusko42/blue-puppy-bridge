import abc

class ILogRecorder(abc.ABC):
    @abc.abstractmethod
    def record_log():
        pass