class ContainerBeingKilled(Exception):
    pass


def deserialize(data):
    """
    Deserialize data to an exception instance.
    """
    exc_type = data.get('exc_type')
    value = data.get('value')
    return RemoteError(exc_type=exc_type, value=value)


class RemoteError(Exception):
    """
    Exception to raise at the caller if an exception occurred in the
    remote worker.
    """

    def __init__(self, exc_type=None, value=""):
        self.exc_type = exc_type
        self.value = value
        message = '{} {}'.format(exc_type, value)
        super(RemoteError, self).__init__(message)


class QueueConsumerStopped(Exception):
    """
    Exception to raise at the caller if current QueueConsumer has been stopped
    """
    pass
