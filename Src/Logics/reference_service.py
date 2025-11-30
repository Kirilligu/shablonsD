from Src.reposity import reposity
from Src.Logics.prototype import Prototype
from Src.Dtos.filter_dto import filter_dto
from Src.Core.validator import operation_exception
from Src.Models.nomenclature_model import nomenclature_model
from Src.Models.range_model import range_model
from Src.Models.group_model import group_model
from Src.Models.storage_model import storage_model
from Src.Models.receipt_model import receipt_model
from Src.Models.transaction_model import transaction_model
from Src.Dtos.range_dto import range_dto
from Src.Dtos.category_dto import category_dto  # это DTO для group
from Src.Dtos.nomenclature_dto import nomenclature_dto
from Src.Dtos.storage_dto import storage_dto
import json
import os
import uuid
from typing import Any, Union


class ReferenceObserver:
    def __init__(self, repo: reposity, json_path: str = "settings.json"):
        self.repo = repo
        self.json_path = json_path

    def on_before_delete(self, item: Any) -> None:
        """Блокирует удаление, если элемент используется"""
        if isinstance(item, nomenclature_model):
            for receipt in self.repo.data.get(reposity.receipt_key(), []):
                for row in receipt.composition:
                    if row.nomenclature == item:
                        raise operation_exception(
                            f"Номенклатура '{item.name}' используется в рецепте '{receipt.name}"
                        )
            for tr in self.repo.data.get(reposity.transaction_key(), []):
                if tr.nomenclature == item:
                    raise operation_exception(
                        f"По номенклатуре '{item.name}'удаление запрещено"
                    )

        elif isinstance(item, storage_model):
            for tr in self.repo.data.get(reposity.transaction_key(), []):
                if tr.storage == item:
                    raise operation_exception(
                        f"Склад '{item.name}' используется- удаление запрещено"
                    )

        elif isinstance(item, group_model):
            for nom in self.repo.data.get(reposity.nomenclature_key(), []):
                if nom.group == item:
                    raise operation_exception(
                        f"Группа '{item.name}' содержит номенклатуру - удаление запрещено"
                    )

        elif isinstance(item, range_model):
            for nom in self.repo.data.get(reposity.nomenclature_key(), []):
                if nom.range == item:
                    raise operation_exception(
                        f"Ед.изм. '{item.name}' используется в номенклатуре - удаление запрещено"
                    )

    def on_after_change(self, changed_item: Any = None):
        self._auto_save_to_json()
        if isinstance(changed_item, storage_model):
            self._recalculate_stock_balances()

    def _recalculate_stock_balances(self):
        pass
    def _auto_save_to_json(self):
        try:
            save_data = {
                "default_refenences": {
                    "storages": [s.to_dto().__dict__ for s in self.repo.data.get(reposity.storage_key(), [])],
                    "categories": [g.to_dto().__dict__ for g in self.repo.data.get(reposity.group_key(), [])],
                    "ranges": [r.to_dto().__dict__ for r in self.repo.data.get(reposity.range_key(), [])],
                    "nomenclatures": [n.to_dto().__dict__ for n in self.repo.data.get(reposity.nomenclature_key(), [])],
                },
                "default_transactions": [t.to_dto().__dict__ for t in self.repo.data.get(reposity.transaction_key(), [])],
                "default_receipts": [r.to_dto().__dict__ for r in self.repo.data.get(reposity.receipt_key(), [])],
            }

            full_data = {}
            if os.path.exists(self.json_path):
                with open(self.json_path, "r", encoding="utf-8") as f:
                    full_data = json.load(f)

            full_data.update(save_data)

            with open(self.json_path, "w", encoding="utf-8") as f:
                json.dump(full_data, f, ensure_ascii=False, indent=4, default=str)

        except Exception as e:
            print(f"[Observer] Ошибка автосохранения: {e}")


class reference_service:
    def __init__(self, repo: reposity):
        self.repo = repo
        self.observer = ReferenceObserver(repo)
        self.type_map = {
            "nomenclature":(reposity.nomenclature_key(),nomenclature_model,nomenclature_dto),
            "storage":(reposity.storage_key(),storage_model,storage_dto),
            "group":(reposity.group_key(),group_model,category_dto),
            "range":(reposity.range_key(),range_model,range_dto),
        }

    def _get_prototype(self, type_key: str):
        return Prototype(self.repo.data.get(type_key, []))
    def _to_dto_object(self, data: Union[dict, Any], dto_class):
        if isinstance(data, dto_class):
            return data
        if not isinstance(data, dict):
            raise operation_exception(f"Ожидался словарь, получено {type(data)}")

        dto = dto_class()
        for key, value in data.items():
            if hasattr(dto, key):
                setattr(dto, key, value)
            elif key == "id":
                dto.id = value
        return dto

    def get_by_id(self, ref_type: str, id: str):
        if ref_type not in self.type_map:
            raise operation_exception("Неверный тип справочник")
        key, _, _ = self.type_map[ref_type]
        proto = self._get_prototype(key)
        result = proto.filter(filter_dto.create_equals_filter("unique_code", id))
        if not result.data:
            raise operation_exception("Элемент не найден")
        return result.data[0]

    def add(self, ref_type: str, dto_data: dict):
        if ref_type not in self.type_map:
            raise operation_exception("Неверный тип")
        key, model_cls, dto_cls = self.type_map[ref_type]
        dto = self._to_dto_object(dto_data, dto_cls)
        cache = {obj.unique_code: obj for objs in self.repo.data.values() for obj in objs}
        item = model_cls.from_dto(dto, cache)
        if not getattr(item, "unique_code", None):
            item.unique_code = str(uuid.uuid4())
        self.repo.data[key].append(item)
        self.observer.on_after_change(item)
        return item.to_dto()

    def update(self, ref_type: str, dto_data: dict):
        if ref_type not in self.type_map:
            raise operation_exception("Неверный тип")
        key, model_cls, dto_cls = self.type_map[ref_type]

        item_id = dto_data.get("id")
        if not item_id:
            raise operation_exception("Не указан id")
        old_item = self.get_by_id(ref_type, item_id)
        dto = self._to_dto_object(dto_data, dto_cls)
        cache = {obj.unique_code: obj for objs in self.repo.data.values() for obj in objs}
        new_item = model_cls.from_dto(dto, cache)
        new_item.unique_code = item_id
        data_list = self.repo.data[key]
        for i, obj in enumerate(data_list):
            if obj.unique_code == item_id:
                data_list[i] = new_item
                break
        else:
            raise operation_exception("Элемент не найден")
        self.observer.on_after_change(new_item)
        return new_item.to_dto()
    def delete(self, ref_type: str, id: str):
        if ref_type not in self.type_map:
            raise operation_exception("Неверный тип")
        key, _, _ = self.type_map[ref_type]
        item = self.get_by_id(ref_type, id)
        self.observer.on_before_delete(item)
        self.repo.data[key] = [x for x in self.repo.data[key] if x.unique_code != id]
        self.observer.on_after_change()
        return {"status": "deleted", "id": id}