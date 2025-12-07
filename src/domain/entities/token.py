class Token:
    def __init__(self, token_id: str):
        self.__id: str = token_id  # Token itself
    
    def get_token(self) -> str:
        return self.__id
    def remove_token(self):  # деструктор лучше поставить?
        self.__id = ""