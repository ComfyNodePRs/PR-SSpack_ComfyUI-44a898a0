import folder_paths
import hashlib
import json
import os
import requests
import shutil

def get_preview_path(name, type):
    file_name = os.path.splitext(name)[0]
    file_path = folder_paths.get_full_path(type, name)

    if file_path is None:
        print(f"Unable to get path for {type} {name}")
        return None
    
    file_path_no_ext = os.path.splitext(file_path)[0]
    item_image = None
    for ext in ["png", "jpg", "jpeg", "preview.png"]:
        has_image = os.path.isfile(file_path_no_ext + "." + ext)
        if has_image:
            item_image = f"{file_name}.{ext}"
            break
        
    return has_image, item_image

def copy_preview_to_temp(file_name):
    if file_name is None:
        return None, None
    base_name = os.path.basename(file_name)
    lora_less = "/".join(file_name.split("/")[1:])

    file_path = folder_paths.get_full_path("loras", lora_less)
    if file_path is None:
        return None, None

    temp_path = folder_paths.get_temp_directory()
    preview_path = os.path.join(temp_path, "lora_preview")
    if not os.path.isdir(preview_path):
        os.makedirs(preview_path)
    preview_path = os.path.join(preview_path, base_name)

    shutil.copyfile(file_path, preview_path)
    return preview_path, base_name

def populate_items(names, type):
    for idx, item_name in enumerate(names):
        has_image, item_image = get_preview_path(item_name, type)

        names[idx] = {
            "content": item_name,
            "image": f"{type}/{item_image}" if has_image else None,
            "type": "loras",
        }
    names.sort(key=lambda i: i["content"].lower())

def load_json_from_file(file_path):
    try:
        with open(file_path, 'r') as json_file:
            data = json.load(json_file)
            return data
    except FileNotFoundError:
        print(f"File not found: {file_path}")
        return None
    except json.JSONDecodeError:
        print(f"Error decoding JSON in file: {file_path}")
        raise

def save_dict_to_json(data_dict, file_path):
    try:
        with open(file_path, 'w') as json_file:
            json.dump(data_dict, json_file, indent=4)
            print(f"Data saved to {file_path}")
    except Exception as e:
        print(f"Error saving JSON to file: {e}")

def get_model_version_info(hash_value):
    api_url = f"https://civitai.com/api/v1/model-versions/by-hash/{hash_value}"
    response = requests.get(api_url)
    
    if response.status_code == 200:
        return response.json()
    else:
        return None
    
def calculate_sha256(file_path):
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            sha256_hash.update(chunk)
    return sha256_hash.hexdigest()

def load_and_save_tags(lora_name, force_fetch):
    json_tags_path = "./loras_tags.json"
    lora_tags = load_json_from_file(json_tags_path)
    output_tags = lora_tags.get(lora_name, None) if lora_tags is not None else None
    if output_tags is not None and not force_fetch:
        return output_tags

    lora_path = folder_paths.get_full_path("loras", lora_name)
    if lora_path is None:
        print(f"[Lora-Auto-Trigger] Unable to find lora: {lora_name}")
        return []

    print("[Lora-Auto-Trigger] calculating lora hash")
    LORAsha256 = calculate_sha256(lora_path)
    print("[Lora-Auto-Trigger] requesting infos")
    model_info = get_model_version_info(LORAsha256)
    
    if model_info is not None and "trainedWords" in model_info:
        print("[Lora-Auto-Trigger] tags found!")
        output_tags = model_info["trainedWords"]
    else:
        print("[Lora-Auto-Trigger] No information found.")
        output_tags = []

    if lora_tags is None:
        lora_tags = {}
    lora_tags[lora_name] = output_tags
    save_dict_to_json(lora_tags, json_tags_path)

    return output_tags

def show_list(list_input):
    i = 0
    output = ""
    for debug in list_input:
        output += f"{i} : {debug}\n"
        i += 1
    return output

def get_metadata(filepath, type):
    filepath = folder_paths.get_full_path(type, filepath)
    with open(filepath, "rb") as file:
        header_size = int.from_bytes(file.read(8), "little", signed=False)

        if header_size <= 0:
            raise BufferError("Invalid header size")

        header = file.read(header_size)
        if header_size <= 0:
            raise BufferError("Invalid header")
        header_json = json.loads(header)
        return header_json["__metadata__"] if "__metadata__" in header_json else None

def sort_tags_by_frequency(meta_tags):
    if meta_tags is None:
        return []
    if "ss_tag_frequency" in meta_tags:
        meta_tags = json.loads(meta_tags["ss_tag_frequency"])
        sorted_tags = {}
        for _, dataset in meta_tags.items():
            for tag, count in dataset.items():
                tag = str(tag).strip()
                sorted_tags[tag] = sorted_tags.get(tag, 0) + count
        return [tag for tag, _ in sorted(sorted_tags.items(), key=lambda item: item[1], reverse=True)]
    return []

def parse_selector(selector, tags_list):
    if not tags_list:
        return ""
    range_index_list = selector.split(",")
    output = {}
    for range_index in range_index_list:
        if ":" not in range_index:
            try:
                index = int(range_index.strip())
                if abs(index) < len(tags_list):
                    output[index] = tags_list[index]
            except ValueError:
                continue
        else:
            start, end = range_index.split(":")
            start = 0 if start == "" else int(start)
            end = len(tags_list) if end == "" else int(end)
            start = len(tags_list) + start if start < 0 else start
            end = len(tags_list) + end if end < 0 else end
            start, end = max(0, min(start, len(tags_list))), max(0, min(end, len(tags_list)))
            output.update({i: tags_list[i] for i in range(start, end)})
    return ", ".join(output.values())

def append_lora_name_if_empty(tags_list, lora_path, enabled):
    if not enabled or len(tags_list) > 0:
        return tags_list
    filename = os.path.splitext(lora_path)[0]
    filename = os.path.basename(filename)

    tags_list.append(filename)
    return tags_list