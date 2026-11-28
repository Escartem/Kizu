"""Built-in functions. bi_name(node) compiles a call to name(...)."""
from compiler.codegen.intrinsics.pen import PenIntrinsics
from compiler.codegen.intrinsics.sprite import SpriteIntrinsics
from compiler.codegen.intrinsics.io import InputIntrinsics
from compiler.codegen.intrinsics.sound import SoundIntrinsics
from compiler.codegen.intrinsics.strings import StringIntrinsics
from compiler.codegen.intrinsics.core import CoreIntrinsics
from compiler.codegen.intrinsics.memory import MemoryIntrinsics


class IntrinsicsMixin(PenIntrinsics, SpriteIntrinsics, InputIntrinsics, SoundIntrinsics, StringIntrinsics, CoreIntrinsics,
                      MemoryIntrinsics):
    pass
