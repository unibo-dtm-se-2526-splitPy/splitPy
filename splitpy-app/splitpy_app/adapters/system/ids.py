"""The ids of the running server: the domain gets new ids only through the IdGenerator port."""

from uuid import UUID, uuid4


class RandomIds:
    def new_id(self) -> UUID:
        return uuid4()
