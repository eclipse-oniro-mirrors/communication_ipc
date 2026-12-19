#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Copyright (c) 2026 Huawei Device Co., Ltd.
Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.

Auto-prepare softbus headers for IPC:
- Detect softbus repository at build time
- If exists: sync latest headers and generate wrapper
- If not exists: use fallback headers
"""

import os
import sys
import re
import shutil
import argparse


def get_script_dir():
    """获取脚本所在目录"""
    return os.path.dirname(os.path.abspath(__file__))


def get_ipc_root():
    """获取 IPC 根目录 (code/foundation/communication/ipc)"""
    return os.path.normpath(os.path.join(get_script_dir(), '..'))


def get_repo_root():
    """获取 code 目录（repo root）"""
    return os.path.normpath(os.path.join(get_ipc_root(), '..', '..', '..'))


def normalize_gn_path(path):
    """将 GN 路径转换为绝对路径"""
    ipc_root = get_ipc_root()
    repo_root = get_repo_root()

    if path.startswith('//'):
        # GN 根路径: //foundation/... -> repo_root + foundation/...
        path = repo_root + path[1:]
    elif path.startswith('./') or path.startswith('../'):
        # 相对路径: 基于 ipc_root
        path = os.path.normpath(os.path.join(ipc_root, path))

    return path


def copy_dir_recursive(src_dir, dst_dir):
    """Copy all files from src_dir to dst_dir recursively"""
    if not os.path.exists(src_dir):
        return

    os.makedirs(dst_dir, exist_ok=True)
    for root, dirs, files in os.walk(src_dir):
        rel_root = os.path.relpath(root, src_dir)
        dst_root = os.path.join(dst_dir, rel_root)
        os.makedirs(dst_root, exist_ok=True)
        for f in files:
            src_file = os.path.join(root, f)
            dst_file = os.path.join(dst_root, f)
            shutil.copy2(src_file, dst_file)
            print("[INFO] Copied: {} -> {}".format(src_file, dst_file))


def fix_include_paths(file_path):
    """Fix include paths in synced headers to use relative paths from root"""

    included_file_to_prefix = {
        "softbus_common.h": "kits/common",
        "softbus_error_code.h": "kits/common",
        "trans_type.h": "kits/transport",
        "socket.h": "kits/transport",
        "inner_socket.h": "inner_kits/transport",
    }

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        print("[WARNING] Failed to read {}: {}".format(file_path, e))
        return

    new_content = content
    for line in content.split('\n'):
        if not line.strip().startswith('#include'):
            continue
        match = re.search(r'#include\s+["<]([^">]+)[">]', line)
        if match is None:
            continue
        included_file = match.group(1)
        # 只修改双引号格式、不带路径的 include
        if ('"' not in line) or ('/' in included_file):
            continue
        prefix = included_file_to_prefix.get(included_file)
        if prefix is None:
            continue
        new_include = prefix + "/" + included_file
        new_content = new_content.replace(
            '"' + included_file + '"',
            '"' + new_include + '"'
        )

    if new_content != content:
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
            print("[INFO] Fixed include paths in: {}".format(file_path))
        except Exception as e:
            print("[WARNING] Failed to write {}: {}".format(file_path, e))


def sync_softbus_headers(src_dir, dst_dir):
    """Sync headers from softbus repository"""
    
    files_to_copy = [
        "kits/transport/socket.h",
        "kits/transport/trans_type.h",
        "kits/bus_center/softbus_bus_center.h",
        "kits/common/softbus_common.h",
        "kits/common/softbus_error_code.h",
        "inner_kits/transport/inner_socket.h",
    ]
    
    copied_count = 0
    for file_rel_path in files_to_copy:
        src_file = os.path.join(src_dir, file_rel_path)
        dst_file = os.path.join(dst_dir, file_rel_path)
        
        if os.path.exists(src_file):
            os.makedirs(os.path.dirname(dst_file), exist_ok=True)
            shutil.copy2(src_file, dst_file)
            fix_include_paths(dst_file)
            print("[INFO] Synced: {} -> {}".format(src_file, dst_file))
            copied_count += 1
        else:
            print("[WARNING] File not found: {}".format(src_file))
    
    return copied_count > 0


def generate_wrapper_header(dst_dir):
    """Generate wrapper header (same as original sync script)"""
    
    wrapper_file = os.path.join(dst_dir, "dsoftbus_interface.h")
    
    wrapper_content = '''/*
 * Auto-generated wrapper header for IPC
 * SOURCE: Softbus latest version (synced at build time)
 * GENERATED: YES
 * DO NOT EDIT MANUALLY
 *
 * This wrapper includes all softbus headers to maintain compatibility
 */

#ifndef DSOFTBUS_INTERFACE_WRAPPER_H
#define DSOFTBUS_INTERFACE_WRAPPER_H

/* Marker: synced from softbus repo */
#define DSOFTBUS_INTERFACE_IS_SYNCED 1

#ifdef __cplusplus
extern "C" {
#endif

/* Include all necessary softbus headers */
#include "kits/common/softbus_common.h"
#include "kits/common/softbus_error_code.h"
#include "kits/bus_center/softbus_bus_center.h"
#include "kits/transport/trans_type.h"
#include "kits/transport/socket.h"
#include "inner_kits/transport/inner_socket.h"

#ifdef __cplusplus
}
#endif

#endif /* DSOFTBUS_INTERFACE_WRAPPER_H */
'''
    
    with open(wrapper_file, 'w', encoding='utf-8') as f:
        f.write(wrapper_content)
    
    print("[INFO] Generated wrapper: {}".format(wrapper_file))


def use_fallback_headers(fallback_dir, dst_dir):
    """Use fallback headers when softbus not available"""
    
    fallback_file = os.path.join(fallback_dir, "dsoftbus_interface.h")
    dst_file = os.path.join(dst_dir, "dsoftbus_interface.h")
    
    if os.path.exists(fallback_file):
        os.makedirs(dst_dir, exist_ok=True)
        shutil.copy2(fallback_file, dst_file)
        print("[INFO] Using fallback: {} -> {}".format(fallback_file, dst_file))
        return True
    else:
        print("[ERROR] Fallback not found: {}".format(fallback_file))
        return False


def main():
    parser = argparse.ArgumentParser(description='Prepare softbus headers for IPC')
    parser.add_argument('--softbus-dir', required=True,
                        help='Softbus interfaces directory')
    parser.add_argument('--fallback-dir', required=True,
                        help='IPC fallback directory')
    parser.add_argument('--output-dir', required=True,
                        help='Final output directory (ipc/config)')
    parser.add_argument('--gen-dir', required=True,
                        help='GN build output directory')
    args = parser.parse_args()

    args.softbus_dir = normalize_gn_path(args.softbus_dir)
    args.fallback_dir = normalize_gn_path(args.fallback_dir)
    args.output_dir = normalize_gn_path(args.output_dir)
    args.gen_dir = normalize_gn_path(args.gen_dir)

    print("[INFO] Paths:")
    print("  softbus-dir: {}".format(args.softbus_dir))
    print("  fallback-dir: {}".format(args.fallback_dir))
    print("  output-dir: {}".format(args.output_dir))
    print("  gen-dir: {}".format(args.gen_dir))

    os.makedirs(args.gen_dir, exist_ok=True)
    
    # Detect softbus at build time (not GN parse time)
    softbus_exists = os.path.exists(args.softbus_dir)
    
    if softbus_exists:
        print("[INFO] Softbus detected, syncing latest headers...")
        
        if sync_softbus_headers(args.softbus_dir, args.gen_dir):
            generate_wrapper_header(args.gen_dir)
            print("[INFO] Successfully synced from softbus")
        else:
            print("[WARNING] Sync failed, falling back...")
            softbus_exists = False
    
    if not softbus_exists:
        print("[INFO] Softbus not available, using fallback...")
        
        if not use_fallback_headers(args.fallback_dir, args.gen_dir):
            print("[ERROR] Failed to prepare headers!")
            sys.exit(1)
        
        print("[INFO] Using fallback headers successfully")
    
    copy_dir_recursive(args.gen_dir, args.output_dir)

    print("[INFO] Preparation completed")
    return 0


if __name__ == "__main__":
    sys.exit(main())