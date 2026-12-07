import os
import struct as structdata
from typing import List, Tuple, TypeVar, overload
import uuid

from test.pythoninfo import dump_info

_T = TypeVar("_T")


def fname_from_table(name_table, fname):
    name = name_table[fname & 0xFFFFFFFF]
    name_suffix = fname >> 32
    if name_suffix:
        name += f"_{name_suffix-1}"
    return name


class Struct:
    SIZE_FORMATS = {
        1: "B",
        2: "H",
        4: "I",
        8: "Q",
    }

    def __init__(self, file_handle):
        self.file_handle = file_handle

    @classmethod
    def parametrize_struct(cls, class_, param_dict):
        for k, v in param_dict.items():
            setattr(class_, k, v)

    @classmethod
    def unpack(cls, struct, data):
        struct_format = "".join(
            [f"{cls.SIZE_FORMATS.get(size, f'{size}s')}" for _, size in struct]
        )
        unpacked_data = structdata.unpack(struct_format, data)
        params = {name: value for (name, _), value in zip(struct, unpacked_data)}
        return params

    @classmethod
    def read(cls, write_class: _T, struct, file_handle) -> _T:
        if not isinstance(struct, list):
            raise ValueError("Struct was not a struct!")

        data = file_handle.read(Struct.get_struct_size(struct))
        cls.parametrize_struct(write_class, cls.unpack(struct, data))
        return write_class

    @classmethod
    def read_raw(cls, struct, file_handle):
        struct_format = "".join(
            [f"{cls.SIZE_FORMATS.get(size, f'{size}s')}" for size in struct]
        )
        data = file_handle.read(sum(struct))
        return structdata.unpack(struct_format, data)

    @classmethod
    def get_struct_size(cls, struct):
        return sum([s[1] for s in struct])


class StructSpawn(Struct):
    params = {}

    def read(self):
        return super().read(self, self.params, self.file_handle)  # To allow chaining

    def print(self):
        print(self)
        return self

    def __str__(self):
        s = ""
        for name, _ in self.params:
            v = getattr(self, name)
            try:
                v = f"{v} (0x{v:2>0X})"
            except Exception:
                pass
            s += f"{name}: {v}\n"
            
        return s

    def __repr__(self):
        return str(self)
    
    def param(self, p):
        return getattr(self, p)
    
    def __getitem__(self, p):
        return self.param(p)


class UAssetHeader(StructSpawn):
    params = [
        (
            "FilePathFName",
            8,
        ),
        ("EngineFilesCount", 8),
        ("UFlags", 4),
        ("DataLocationInUCas", 4),
        ("NameTableOffset", 4),
        ("NameTableSize", 4),
        ("UnkData1Offset", 4), # Probably bulk? Unsure
        ("UnkData1Size", 4),
        ("ImportTableLocation", 4),
        ("ExportsLocation", 4),
        ("UnkTable2Location", 4),
        ("UnkTableOffset", 4),
        ("UnkTableSize", 8),
    ]


class ExportTableEntry(StructSpawn):
    params = [
        ("ObjectLocation", 8),
        ("ObjectSize", 8),
        ("ObjectName", 8),
        ("OuterIndex", 8),
        ("ClassIndex", 8),
        ("SuperIndex", 8),
        ("TemplateIndex", 8),
        ("GlobalImportIndex", 8),
        ("ObjectFlags", 8),
    ]

    def __str__(self, name_table: List[str]):
        offset = self["ObjectLocation"]
        size = self["ObjectSize"]

        _name = self["ObjectName"]
        name = fname_from_table(name_table, _name)
        class_ = self["ObjectFlags"] # Change later

        unk1 = ImportObjectIndex(self["OuterIndex"], name_table)
        unk2 = ImportObjectIndex(self["ClassIndex"], name_table)
        unk3 = ImportObjectIndex(self["SuperIndex"], name_table)

        template_index = ImportObjectIndex(self["TemplateIndex"], name_table)
        global_index = ImportObjectIndex(self["GlobalImportIndex"], name_table)

        s = f"@{offset:X} (Size {size:X}): {name} ({class_:X}) [{unk1} | {unk2} | {unk3} | {template_index} | {global_index}]"
        return s

class ImportObjectIndex:
    TYPES_MAP = {0: "Export", 1: "ScriptImport", 2: "PackageImport", 3: "InvalidImport"}

    def __init__(self, type_and_id: int, name_table = []):
        obj_type = (type_and_id >> 62) & 3
        value = type_and_id & ((1 << 62) - 1)

        imported_package_index = (value >> 32) & 0xFFFFFFFF if obj_type == 2 else None
        imported_export_hash_index = value & 0xFFFFFFFF if obj_type == 2 else None

        self.type_raw = obj_type
        self.value = value
        self.type = self.TYPES_MAP[obj_type]
        self.imported_package_index = imported_package_index
        self.imported_export_hash_index = imported_export_hash_index

        self.name_table = name_table

    def __str__(self, name_table: List[str] = []):
        if not name_table:
            name_table = self.name_table
        # if not name_table: # Remove temporarily
        #     raise ValueError(f"Cannot use name table!")
        type = self.type
        imported_package_index = self.imported_package_index
        imported_export_hash_index = self.imported_export_hash_index

        s = f"{type}: "
        if type == "PackageImport":
            s += f"{imported_package_index} {imported_export_hash_index}"
        elif type == "Export":
            s += f"{self.value}" # Should resolve the export from the exports table and print that
        else:
            s += f"{self.value}"
        return s

class ImportTableEntry(StructSpawn):
    params = [
        ("Entry", 8)
    ]

    def read(self):
        super().read()
        self.import_ = ImportObjectIndex(self["Entry"])

        return self

    def __str__(self,):
        s = f"Import: {self.import_}"
        return s


class UnkTableArc(StructSpawn):
    params = [
        ("FromExportBundleIndex", 4),
        ("ToExportBundleIndex", 4),
    ]

    def __str__(self):
        s = f"{self['FromExportBundleIndex']} -> {self['ToExportBundleIndex']}"
        return s


class UnkTableEntry(StructSpawn):
    params = [
        ("ImportedPackageId", 8),
        ("ArcCount", 4),
    ]

    def read(self):
        super().read()
        self.arcs = [UnkTableArc(self.file_handle).read() for _ in range(self["ArcCount"])]

        return self

    def __str__(self, name_table: List[str] = []):
        package_id = self["ImportedPackageId"]
        arcs = ", ".join(str(arc) for arc in self.arcs)

        s = f"Import {package_id:0>16X} with Arcs [{arcs}]"
        return s


class FName:
    def __init__(self, length, string):
        self.length = length
        self.string = string


class UAsset:
    def __init__(self, f, dump_raw: bool = False, dump_parsed: bool = False, dump_folder: str = ""):
        if isinstance(f, str):
            self.file_name = os.path.basename(f)  # Get only the file name from the full path
            f = open(f, "rb")
        else:
            self.file_name = os.path.basename(f.name)  # Get only the file name from the open file object

        self.file_handle = f
        self.dump_raw_flag = dump_raw
        self.dump_parsed_flag = dump_parsed
        if (self.dump_raw or self.dump_parsed) and not dump_folder:
            print(f"Defaulting dump folder to `extracted` since value was empty")
            dump_folder = "extracted"
        self.dump_folder = dump_folder

    def get_dump_location(self, *path):
        dump = os.path.join(self.dump_folder, self.file_name, *path)
        os.makedirs(os.path.dirname(dump), exist_ok=True)
        return dump

    def dump_raw(self, obj, *path, extension=".uAsset"):
        path = self.get_dump_location("Raw", *path)
        path += extension
        with open(path, "wb") as f:
            return f.write(obj)

    def dump_parsed(self, obj, *path, enum="hex", extension=".txt"):
        path = self.get_dump_location("Parsed", *path)
        path += extension
        if enum in [None, ""]:
            format = "{v}"
        elif enum == "int":
            format = "{i:d}: {v}"
        else:
            format = "{i:0>2X}: {v}"

        with open(path, "w") as f:
            if not hasattr(obj, "__iter__"):
                obj = str(obj).split("\n")
            i = 0
            for i, line in enumerate(obj):
                try:
                    line = line.__str__(self.name_table) # type: ignore
                except Exception:
                    line = str(line)
                line = format.format(i=i, v=line)
                f.write(line + "\n")
        return i

    def get_header(self, header):
        return getattr(self.header, header)

    def init_uasset(self):
        self.header = UAssetHeader(self.file_handle).read()

        self.name_table = list(self.read_name_table())       

        self.file_handle.seek(self.get_header("UnkData1Offset"))
        self.unk_data_1 = self.file_handle.read(self.get_header("UnkData1Size"))

        self.import_table = list(self.read_imports_table())
        self.export_table = list(self.read_exports_table())
        self.unk_table_2 = self.file_handle.read(
            self.get_header("UnkTableOffset") - self.get_header("UnkTable2Location")
        )
        self.unk_table = list(self.read_unk_table()) # Fix this function

        # self.file_handle.seek(self.get_header("ImportDataOffset"))
        # self.import_data = self.file_handle.read(self.get_header("ImportDataSize"))

        # self.table0 = self.file_handle.read(
        #     self.get_header("ExportsLocation") - self.get_header("Table0Location")
        # )
        # self.export_table = list(self.read_exports_table())
        # self.table2 = self.file_handle.read(
        #     self.get_header("ImportTableOffset") - self.get_header("Table2Location")
        # )
        # self.import_table = list(self.read_imports_table())

        if self.dump_raw_flag:
            # self.dump_raw(self.import_data, "ImportData")
            self.dump_raw(self.unk_data_1, "data_1")
            self.dump_raw(self.unk_table_2, "table_2")

        if self.dump_parsed_flag:
            self.dump_parsed(self.header, "Header", enum="")
            self.dump_parsed(self.name_table, "NameTable")
            self.dump_parsed(self.export_table, "ExportTable")
            self.dump_parsed(self.unk_table, "UnknownTable")
            self.dump_parsed(self.import_table, "ImportTable")

        return self # For Chaining

    @property
    def exports(self):
        yield from self.read_exports()

    def read_name_table(self):
        cur_tell = self.file_handle.tell()
        while self.file_handle.tell() - cur_tell < self.get_header("NameTableSize"):
            name_size = self.read([2])[0]
            name_size = int.from_bytes(
                name_size.to_bytes(2, byteorder="little"), byteorder="big" # type: ignore
            )
            name = self.read(name_size).decode("utf-8")
            yield name
        if self.dump_raw_flag:
            done_tell = self.file_handle.tell()
            self.file_handle.seek(cur_tell)
            self.dump_raw(self.file_handle.read(done_tell-cur_tell), "NameTable")

    def read_exports_table(self):
        size = self.get_header("UnkTable2Location") - self.get_header("ExportsLocation")
        cur_tell = self.file_handle.tell()
        while self.file_handle.tell() - cur_tell < size:
            yield ExportTableEntry(self.file_handle).read()
        
        if self.dump_raw_flag:
            done_tell = self.file_handle.tell()
            self.file_handle.seek(cur_tell)
            self.dump_raw(self.file_handle.read(done_tell-cur_tell), "ExportTable")

    def read_imports_table(self):
        size = self.get_header("ExportsLocation") - self.get_header("ImportTableLocation")
        cur_tell = self.file_handle.tell()
        while self.file_handle.tell() - cur_tell < size:
            yield ImportTableEntry(self.file_handle).read()
        
        if self.dump_raw_flag:
            done_tell = self.file_handle.tell()
            self.file_handle.seek(cur_tell)
            self.dump_raw(self.file_handle.read(done_tell-cur_tell), "ImportTable")

    def read_unk_table(self):
        size = self.header["UnkTableSize"]
        loc = self.header["UnkTableOffset"]
        imports_count = int.from_bytes(self.read(4), "little")
        for _ in range(imports_count):
            yield UnkTableEntry(self.file_handle).read()
        assert self.file_handle.tell() - loc == size # Make sure I read correctly

        if self.dump_raw_flag:
            self.file_handle.seek(loc)
            self.dump_raw(self.file_handle.read(size), "unk_table")

    def read_exports(self):
        for i, export in enumerate(self.export_table):
            size: int = export.ObjectSize  # type: ignore
            # file_location: int = export.ObjectLocation - self.get_header("DataLocationInUCas") # type: ignore

            file_name = f"{i}_{self.fname_to_name(export.ObjectName)}_{export.ObjectFlags:x}"  # type: ignore

            data = self.read(size)
            if self.dump_raw_flag:
                self.dump_raw(data, "Exports", file_name, extension="")
            yield file_name, data

    def read_struct(self, struct):
        if not isinstance(struct[0], (list, tuple)):
            return Struct.read_raw(struct, self.file_handle)
        return Struct.read(self, struct, self.file_handle)

    @overload
    def read(self, size: list, *args, **kwargs) -> Tuple[bytes]: ...

    @overload
    def read(self, size: int, *args, **kwargs) -> bytes: ...

    def read(self, size, *args, **kwargs):
        if isinstance(size, list):  # Assumes a struct info
            return self.read_struct(size)
        return self.file_handle.read(size, *args, **kwargs)

    def fname_to_name(self, fname):
        # return self.name_table[fname]
        # Use proper FName in UE format
        return fname_from_table(self.name_table, fname)


if __name__ == "__main__":
    try:
        # f = "services/MK12UAssetExtractor/src/SubZero_Fatalities.uasset"
        f = ""
        d = UAsset(f).init_uasset()
    except FileNotFoundError:
        # f = "SubZero_Fatalities.uasset"
        # f = "Announcer_SeasonOfSoulEater.uasset"
        f = "MavadoKAM_Kameo.uasset"
        d = UAsset(f).init_uasset()
    print(dict(d.exports))
