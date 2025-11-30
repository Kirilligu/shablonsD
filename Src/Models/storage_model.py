from Src.Core.entity_model import entity_model
from Src.Core.validator import validator
from Src.Dtos.storage_dto import storage_dto
import uuid

"""
Модель склада
"""
class storage_model(entity_model):
    __address:str = ""

    """
    Адрес
    """
    @property
    def address(self) -> str:
        return self.__address.strip()
    
    @address.setter
    def address(self, value:str):
        validator.validate(value, str)
        self.__address = value.strip()


    """
    Фабричный метод из Dto
    """
    @staticmethod
    def from_dto(dto: storage_dto, cache: dict):
        item = storage_model()
        item.name = dto.name
        if hasattr(dto, "address"):
            item.address = dto.address
        if hasattr(dto, "id") and dto.id:
            item.unique_code = dto.id
        else:
            item.unique_code = str(uuid.uuid4())
        return item
    

    """
    Фабричный метод для первода в dto
    """
    def to_dto(self) -> storage_dto:
        dto = storage_dto()
        dto.name = self.name
        dto.address = self.address
        dto.id = self.unique_code
        return dto

    