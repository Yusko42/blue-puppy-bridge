import abc

class INotificationService(abc.ABC):
    @abc.abstractmethod
    def notificate():
        pass