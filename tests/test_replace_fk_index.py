from __future__ import annotations

import asyncio
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from tortoise import Model, Tortoise, fields
from tortoise.exceptions import IntegrityError

from aerich import Command
from aerich.models import Aerich
from conftest import default_db
from tests._utils import requires_dialect


class Guild(Model):
    id = fields.IntField(primary_key=True)


class Member(Model):
    guild = fields.ForeignKeyField("models.Guild")
    user_id = fields.IntField()
    name = fields.CharField(max_length=50)

    class Meta:
        unique_together = (("guild", "user_id"),)


async def check_replace_fk_index(migrations: Path) -> None:
    connection = {
        **default_db,
        "credentials": {
            **default_db["credentials"],
            "database": f"test_aerich_replace_fk_index_{uuid4().hex}",
        },
    }
    config = {
        "connections": {"default": connection},
        "apps": {
            "models": {"models": [__name__, "aerich.models"], "default_connection": "default"},
        },
    }
    await Tortoise.init(config=config, _create_db=True)
    try:
        command = Command(config, location=str(migrations))
        await command.init_db(safe=True)
        db = Tortoise.get_connection("default")
        indexes = await db.execute_query_dict(
            "SHOW INDEX FROM `member` WHERE Column_name = 'guild_id' AND Seq_in_index = 1"
        )
        # The old unique index is the only index that can support the foreign key.
        assert len(indexes) == 1
        assert indexes[0]["Non_unique"] == 0

        guild = await Guild.create(id=1)
        original = await Member.create(guild=guild, user_id=1, name="alice")

        # Field order in a snapshot can differ between Python processes.
        snapshot = await Aerich.get(app="models")
        snapshot.content["models.Member"]["data_fields"].reverse()
        await snapshot.save()
        Member._meta.unique_together = (("guild", "name"),)
        await command.init()
        migration = await command.migrate("replace_member_unique", no_input=True)
        assert migration

        conflicting = await Member.create(guild=guild, user_id=2, name="alice")
        with pytest.raises(IntegrityError):
            await command.upgrade()
        with pytest.raises(IntegrityError):
            await Member.create(guild=guild, user_id=1, name="bob")
        await conflicting.delete()
        assert await command.upgrade() == [migration]

        with pytest.raises(IntegrityError):
            await Member.create(guild=guild, user_id=2, name="alice")
        with pytest.raises(IntegrityError):
            await Member.create(guild_id=guild.pk + 1, user_id=2, name="bob")
        new_member = await Member.create(guild=guild, user_id=1, name="bob")
        await new_member.delete()

        assert await command.downgrade(version=-1, delete=False) == [migration]
        with pytest.raises(IntegrityError):
            await Member.create(guild=guild, user_id=1, name="bob")
        await Member.create(guild=guild, user_id=2, name="alice")
        assert await Member.filter(pk=original.pk, guild=guild, user_id=1, name="alice").exists()
        await guild.delete()
        assert not await Member.all().exists()
    finally:
        await Tortoise._drop_databases()


@requires_dialect("mysql")
def test_replace_unique_together_supporting_foreign_key(tmp_path: Path) -> None:
    # Isolate the models and Aerich's migration state from the session fixtures.
    result = subprocess.run(
        [sys.executable, "-m", "tests.test_replace_fk_index", str(tmp_path / "migrations")],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


if __name__ == "__main__":
    asyncio.run(check_replace_fk_index(Path(sys.argv[1])))
