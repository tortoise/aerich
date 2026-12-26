import pytest
from models import Shop


@pytest.mark.anyio
async def test_1():
    assert await Shop.create(name="shop")


@pytest.mark.anyio
async def test_2():
    from models import Category, Employee

    root = await Category.create(name="root")
    child = await Category.create(name="child", parent=root)
    assert await root.children.all() == [child]

    shop = await Shop.create(name="shop")
    manager = await Employee.create(name="manager", shop=shop)
    employee = await Employee.create(name="employee", shop=shop, manager=manager)
    assert await manager.reports.all() == [employee]
