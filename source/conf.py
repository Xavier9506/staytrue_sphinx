# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = 'staytrue'
copyright = '2026, xavier'
author = 'xavier'
release = '0.1'

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    'sphinx.ext.duration',
    'myst_parser',
    'sphinxcontrib.mermaid',
]

templates_path = ['_templates']
exclude_patterns = []
language = 'zh_CN'
source_suffix = {
    '.rst': 'restructuredtext',
    '.md': 'markdown',
}

# -- MyST (Markdown) --------------------------------------------------------
myst_enable_extensions = ['tasklist']
myst_heading_anchors = 3
# 让 ```mermaid 围栏直接交给 sphinxcontrib-mermaid 处理，正文无需改写
myst_fence_as_directive = ['mermaid']

# -- Mermaid ----------------------------------------------------------------
# 使用本地打包的 mermaid（MIT，来源 npm mermaid@11.12.1），对外发布时不依赖 CDN
mermaid_use_local = 'js/mermaid.min.mjs'
mermaid_output_format = 'raw'

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = 'classic'
html_static_path = ['_static']
html_css_files = ['custom.css']
html_theme_options = {
    "rightsidebar": "false",
}
# 确保 certificates 目录被复制到构建输出目录
#
# 注意：rst 中使用的是普通超链接（`文本 <certificates/xxx.pdf>`_），
# Sphinx 不会自动把这类随文档附带的二进制文件复制到输出目录，
# 因此需要在构建结束时手动复制（Read the Docs 上同样生效）。
import os
import re
import shutil

from sphinx.util import logging

logger = logging.getLogger(__name__)

# 证书/附件所在目录（相对于各文档所在目录）
ASSET_DIRS = ('certificates',)


def _exists_exact_case(path):
    """按文件名精确大小写判断文件是否存在。

    Windows/macOS 文件系统不区分大小写，本地构建总是通过；
    Read the Docs 运行在 Linux 上（区分大小写），文件名大小写不一致会导致 404。
    """
    parent, name = os.path.split(path)
    if not os.path.isdir(parent):
        return False
    return name in os.listdir(parent)


def check_certificate_links(app):
    """构建开始时校验文档中的本地 pdf 链接是否真实存在（区分大小写）。"""
    pattern = re.compile(r'<([^<>\s]+\.pdf)>|(?<![\w<])([A-Za-z0-9_./-]+\.pdf)', re.IGNORECASE)
    for root, _dirs, files in os.walk(app.srcdir):
        for filename in files:
            if not filename.endswith(('.rst', '.md')):
                continue
            doc_path = os.path.join(root, filename)
            with open(doc_path, encoding='utf-8') as fh:
                content = fh.read()
            for lineno, line in enumerate(content.splitlines(), start=1):
                for match in pattern.finditer(line):
                    target = match.group(1) or match.group(2)
                    if not target or '://' in target or target.startswith('/'):
                        continue
                    if not any(part in target for part in ASSET_DIRS):
                        continue
                    local = os.path.normpath(os.path.join(root, target))
                    if not _exists_exact_case(local):
                        logger.warning(
                            '附件链接失效（文件不存在或大小写不一致），'
                            '在 Linux（Read the Docs）上会 404：%s:%s -> %s',
                            os.path.relpath(doc_path, app.srcdir), lineno, target,
                            location=(doc_path, lineno),
                        )


def _copy_file(src, dst):
    """复制单个文件；目标存在且为只读时先去掉只读属性。"""
    if os.path.exists(dst):
        try:
            os.chmod(dst, os.stat(dst).st_mode | 0o200)
        except OSError:
            pass
    shutil.copyfile(src, dst)


def copy_certificates(app, exception):
    """构建结束后把各模组 certificates 目录完整复制到输出目录。"""
    if exception:
        return
    modules_dir = os.path.join(app.srcdir, 'modules')
    if not os.path.isdir(modules_dir):
        return
    for module_name in os.listdir(modules_dir):
        module_path = os.path.join(modules_dir, module_name)
        if not os.path.isdir(module_path):
            continue
        for asset_dir in ASSET_DIRS:
            src_dir = os.path.join(module_path, asset_dir)
            if not os.path.isdir(src_dir):
                continue
            dest_dir = os.path.join(app.outdir, 'modules', module_name, asset_dir)
            try:
                shutil.copytree(src_dir, dest_dir, dirs_exist_ok=True)
                continue
            except Exception as exc:  # noqa: BLE001 - 整体复制失败时退化为逐文件复制
                logger.debug('整体复制 %s 失败：%s，改为逐文件复制', src_dir, exc)
            for current, _subdirs, files in os.walk(src_dir):
                rel = os.path.relpath(current, src_dir)
                target_dir = dest_dir if rel == '.' else os.path.join(dest_dir, rel)
                os.makedirs(target_dir, exist_ok=True)
                for name in files:
                    try:
                        _copy_file(os.path.join(current, name), os.path.join(target_dir, name))
                    except Exception as exc:  # noqa: BLE001 - 复制失败不应中断整个构建
                        logger.warning('复制文件失败：%s（%s）', name, exc)


def setup(app):
    app.connect('builder-inited', check_certificate_links)
    app.connect('build-finished', copy_certificates)

# EPUB options
epub_show_urls = 'inline'