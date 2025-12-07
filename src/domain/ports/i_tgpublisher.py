import abc

class ITgPublisher(abc.ABC):
    @abc.abstractmethod
    def send_post(self, tg_domain: str, payload: list):
        pass