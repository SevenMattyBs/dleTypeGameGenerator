

def get_file_contents(file_ref):
    with open(file_ref, "r", encoding="utf-8") as file:
        return file.read()
