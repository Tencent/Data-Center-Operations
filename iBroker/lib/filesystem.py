import os


def file_exists(filename: str) -> bool:
    """
    判断一个文件或目录是否存在, 存在返回true, 否则返回false
    :param filename:
    :return:
    """
    return os.path.exists(filename)


def file_base_name(filename: str) -> str:
    """获取某个文件路径的具体文件名称"""
    return os.path.basename(filename)


def get_files_by_dir(pathname: str):
    """
    获取某一个目录下的所有文件列表, 不包括目录, 也不包括子目录下的文件
    :param pathname:
    :return:
    """
    if not file_exists(pathname):
        return list()

    for curdir, _, files in os.walk(pathname):
        if curdir == pathname:
            return files

    return list()


def get_dirs_by_dir(pathname: str):
    """
    获取某一个目录下的所有一级子目录列表, 不包括文件, 也不包括二级子目录
    :param pathname:
    :return:
    """
    if not file_exists(pathname):
        return list()

    for curdir, subdirs, _ in os.walk(pathname):
        if curdir == pathname:
            return subdirs

    return list()


def get_all_files_by_dirs(dirname: str) -> list:
    """
    获取一个目录下的所有文件列表，也包括子目录中的所有文件，但不包括子目录本身
    :param dirname:
    :return:
    """
    if not file_exists(dirname):
        return list()

    filelist = []
    for curdir, _, files in os.walk(dirname):
        if files:
            for fname in files:
                filelist.append(curdir.rstrip('\\/') + os.path.sep + fname)
    return filelist


def read_lines(filename: str, encoding="UTF-8") -> list:
    """
    将一个文件中的内容读取到list中，过滤掉空行，以及每行的前后空格，并返回
    :param filename:
    :param encoding:
    :return:
    """
    retval = []

    # 使用with方式开打文件，确保文件最终是关闭的
    with open(filename, "r", encoding=encoding) as fdobj:
        vlist = fdobj.readlines()
        if len(vlist) > 0:
            for val in vlist:
                val = str.strip(val)
                if len(val) > 0:
                    retval.append(val)
    return retval


def read_file_all(filename: str, encoding="UTF=8") -> str:
    """
    读取整个文件
    :param filename:
    :param encoding:
    :return:
    """
    with open(filename, "r", encoding=encoding) as fdobj:
        return fdobj.read()


def file_append_content(filename: str, data: str, encoding: str = "UTF-8"):
    """
    将数据写入到一个指定的文件中，并附加到文件内容的最后，如果文件不存在，则创建一个新文件
    :param filename:
    :param data:
    :param encoding:
    :return:
    """
    with open(filename, "a", encoding=encoding) as fdobj:
        fdobj.write(data + "\n")


def file_put_content(filename: str, data: str, encoding: str = "UTF-8"):
    """
    将数据写入到一个文件中，如果文件已经存在，则覆盖已存在的文件
    :param filename:
    :param data:
    :param encoding:
    :return:
    """
    with open(filename, "w", encoding=encoding) as fdobj:
        fdobj.write(data)


def makedirs(pathname: str):
    """
    创建文件目录，支持多级
    :param pathname:
    :return:
    """
    os.makedirs(pathname, 0o777, True)
