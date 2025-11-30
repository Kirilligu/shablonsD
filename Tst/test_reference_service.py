import pytest
import os
from Src.start_service import start_service
from Src.Logics.reference_service import reference_service
from Src.reposity import reposity

@pytest.fixture(scope="function")
def clean_service():
    s = start_service()
    repo = s._start_service__repo
    # Полная очистка всех данных
    repo._reposity__data = {}
    repo.initalize()
    s._start_service__cache.clear()
    yield s
    repo._reposity__data = {}


@pytest.fixture
def ref(clean_service):
    """
    возвращает экземпляр reference_service с чистым репозиторием.
    """
    return reference_service(clean_service)

@pytest.fixture
def temp_file(tmp_path):
    """
    создаёт временный файл test_settings.json для проверки автосохранения
    """
    file_path = tmp_path / "test_settings.json"
    file_path.write_text("{}", encoding="utf-8")
    return str(file_path)

def test_add_and_get_storage(ref):
    """
    Тест: добавление склада и получение его по сгенерированному ID
    Проверяет:
    -Корректность возвращаемого DTO
    -Генерацию ID
    -Получение объекта через get_by_id()
    """
    #добавление склада
    added_dto = ref.add("storage", {
        "name": "Центральный склад",
        "address": "Иркутск, ул. Ленина 5",
        "is_active": True
    })
    #проверка DTO
    assert added_dto.name == "Центральный склад"
    assert added_dto.address == "Иркутск, ул. Ленина 5"
    assert hasattr(added_dto, "id"), "ID должен быть сгенерирован автоматически"
    storage_id = added_dto.id
    #Получение по ID
    got_model = ref.get_by_id("storage", storage_id)

    #Проверка, что модель содержит те же данные
    assert got_model.name == "Центральный склад"
    assert got_model.address == "Иркутск, ул. Ленина 5"

def test_update_storage(ref):
    """
    Тест: обновление существующего склада
    Проверяет:
    -Изменение полей
    -Сохранение того же ID
    -Обновление в репозитории
    """
    #добавляем склад
    added = ref.add("storage", {
        "name": "Старый склад",
        "address": "ул. Лермонтова"
    })
    old_id = added.id

    #обновляем
    updated_dto = ref.update("storage", {
        "id": old_id,
        "name": "Новый склад",
        "address": "ул. Гагарина",
        "is_active": False
    })

    #проверка DTO после обновления
    assert updated_dto.name == "Новый склад"
    assert updated_dto.address == "ул. Гагарина"
    assert updated_dto.id == old_id
    #проверка, что в модели данные обновились
    model = ref.get_by_id("storage", old_id)
    assert model.name == "Новый склад"


def test_auto_save_works(ref, temp_file, monkeypatch):
    """
    Тест: проверка автосохранения в settings.json после добавления
    """
    monkeypatch.setattr(ref.observer, "json_path", temp_file)
    #добавляем склад
    added = ref.add("storage", {
        "name": "Автосейв склад",
        "address": "Тестовая улица"
    })

    # вызываем сохранение
    ref.observer.on_after_change()

    #Читаем файл и проверяем содержимое
    with open(temp_file, "r", encoding="utf-8") as f:
        content = f.read()

    assert "Автосейв склад" in content, "Название склада должно сохраниться"
    assert added.id in content, "ID склада должен быть в JSON"
    assert "storages" in content, "Должна быть секция storages"

def test_prototype_is_used(monkeypatch, ref):
    """
    проверка, что в get_by_id() действительно используется Prototype.filter().
    Перехватывает вызов filter() и проверяет, что он был.
    """
    calls = []
    original_get_proto = ref._get_prototype
    def mocked_get_prototype(type_key):
        proto = original_get_proto(type_key)
        original_filter = proto.filter
        def mocked_filter(*args, **kwargs):
            calls.append(1)
            return original_filter(*args, **kwargs)
        proto.filter = mocked_filter
        return proto

    #подменяем метод
    monkeypatch.setattr(ref, "_get_prototype", mocked_get_prototype)

    # Вызываем get_by_id - должен сработать filter
    with pytest.raises(Exception, match="Элемент не найден"):
        ref.get_by_id("storage", "non-existing-id")
    assert len(calls) > 0, "Prototype.filter должен быть вызван — значит, прототип используется!"

def test_delete_storage_works(ref):
    """
    Тест: удаление склада.
    Проверяет:
    -успешное удаление
    -Отсутствие элемента после удаления
    """
    #добавляем склад
    added = ref.add("storage", {
        "name": "Склад для удаления",
        "address": " адрес"
    })
    delete_id = added.id
    result = ref.delete("storage", delete_id)

    #Проверка результата
    assert result["status"] == "deleted"
    assert result["id"] == delete_id

    #Проверка, что больше не существует
    with pytest.raises(Exception, match="Элемент не найден"):
        ref.get_by_id("storage", delete_id)