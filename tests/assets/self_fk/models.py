from tortoise import Model, fields


class Shop(Model):
    name = fields.CharField(max_length=20)
