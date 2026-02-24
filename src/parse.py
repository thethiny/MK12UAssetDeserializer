import os

from .reader import UAssetSerializer
from .uasset import UAsset

def extract_uasset(file_path: str, dump_raw: bool = False, dump_parsed: bool = False, dump_loc: str = ""):
    asset = UAsset(file_path, dump_raw, dump_parsed, dump_loc)
    asset.init_uasset()
    for file_name, file_data in asset.exports:
        yield file_name, file_data, asset.name_table

def parse_export(file_name, file_data, name_table):
    try:
        file_type = int(file_name.rsplit("_", 1)[-1], 16) # Need to parse global array to get this
        if file_type not in [0xb, 0x39]:
            raise ValueError # unknown type
    except ValueError:
        print(f"File {file_name} has no known type!")
        return {"__error": f"Unsupported type {file_type:0>2X}"}

    print(f"File {file_name} has {len(file_data)} bytes and type {file_type:0>2X}")
    reader = UAssetSerializer(name_table, file_data)
    export_content = UAssetSerializer.ChainDict()

    try:
        while not reader:
            key, value = reader.deserialize()
            export_content[key] = value
    except Exception as e:
        if e.args[0].startswith("Out of bound"):
            export_content["__error"] = f"Error at {reader.file_handle.tell()} / {reader.file_size}"
        else:
            raise Exception(f"Error at Tell {reader.file_handle.tell()} ({reader.file_handle.tell():x}) for {file_name}: {e}")

    print("Parsing Complete")
    return export_content
