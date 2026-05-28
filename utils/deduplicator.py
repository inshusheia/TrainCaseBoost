#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
去重器
基于URL哈希和图片内容哈希进行去重
"""

import os
import json
import hashlib
from pathlib import Path


class Deduplicator:
    """图片去重器"""

    def __init__(self, cache_file='./dedup_cache.json'):
        self.cache_file = Path(cache_file)
        self.url_hashes = set()
        self.content_hashes = set()
        self._load_cache()

    def _load_cache(self):
        """加载去重缓存"""
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.url_hashes = set(data.get('url_hashes', []))
                    self.content_hashes = set(data.get('content_hashes', []))
            except:
                pass

    def _save_cache(self):
        """保存去重缓存"""
        with open(self.cache_file, 'w', encoding='utf-8') as f:
            json.dump({
                'url_hashes': list(self.url_hashes),
                'content_hashes': list(self.content_hashes),
            }, f, ensure_ascii=False, indent=2)

    def is_url_downloaded(self, url):
        """检查URL是否已下载"""
        url_hash = hashlib.md5(url.encode()).hexdigest()
        return url_hash in self.url_hashes

    def add_url(self, url):
        """添加已下载的URL"""
        url_hash = hashlib.md5(url.encode()).hexdigest()
        self.url_hashes.add(url_hash)
        self._save_cache()

    def is_content_duplicate(self, file_path):
        """检查文件内容是否重复"""
        try:
            with open(file_path, 'rb') as f:
                content_hash = hashlib.md5(f.read()).hexdigest()
            return content_hash in self.content_hashes
        except:
            return False

    def add_content(self, file_path):
        """添加已下载的文件内容哈希"""
        try:
            with open(file_path, 'rb') as f:
                content_hash = hashlib.md5(f.read()).hexdigest()
            self.content_hashes.add(content_hash)
            self._save_cache()
        except:
            pass

    def check_and_add(self, url, file_path):
        """
        检查并添加去重记录
        :return: True if duplicate, False if new
        """
        url_hash = hashlib.md5(url.encode()).hexdigest()

        # URL去重
        if url_hash in self.url_hashes:
            return True

        # 内容去重
        try:
            with open(file_path, 'rb') as f:
                content_hash = hashlib.md5(f.read()).hexdigest()
            if content_hash in self.content_hashes:
                # URL不同但内容相同，也认为是重复
                self.url_hashes.add(url_hash)
                self._save_cache()
                return True
            self.content_hashes.add(content_hash)
        except:
            pass

        self.url_hashes.add(url_hash)
        self._save_cache()
        return False
