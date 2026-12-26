from tortoise import Model, fields


class Shop(Model):
    name = fields.CharField(max_length=20)


class Category(Model):
    name = fields.CharField(max_length=20)
    parent = fields.ForeignKeyField("models.Category", related_name="children", null=True)


class Employee(Model):
    name = fields.CharField(max_length=20)
    shop = fields.ForeignKeyField("models.Shop", related_name="employees")
    manager = fields.ForeignKeyField("models.Employee", related_name="reports", null=True)
