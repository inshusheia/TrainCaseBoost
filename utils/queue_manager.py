#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
队列管理器
管理待处理图片队列，支持断点续传
"""

import os
import json
import shutil
from pathlib import Path


class QueueManager:
    """源图片队列管理"""

    def __init__(self, source_dir='./source_images', processed_dir='./processed',
                 progress_file='./progress.json'):
        self.source_dir = Path(source_dir)
        self.processed_dir = Path(processed_dir)
        self.progress_file = Path(progress_file)

        # 确保目录存在
        self.source_dir.mkdir(exist_ok=True)
        self.processed_dir.mkdir(exist_ok=True)

        # 加载进度
        self.progress = self._load_progress()

    def _load_progress(self):
        """加载进度"""
        if self.progress_file.exists():
            try:
                with open(self.progress_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        return {'completed': [], 'failed': []}

    def _save_progress(self):
        """保存进度"""
        with open(self.progress_file, 'w', encoding='utf-8') as f:
            json.dump(self.progress, f, ensure_ascii=False, indent=2)

    def get_pending_images(self):
        """
        获取待处理的图片列表
        只返回 .jpg/.jpeg/.png 格式
        """
        valid_exts = ('.jpg', '.jpeg', '.png')

        # 扫描源目录
        pending = []
        for ext in valid_exts:
            for img_path in self.source_dir.rglob(f'*{ext}'):
                img_path = img_path.resolve()

                # 检查是否已处理
                if str(img_path) in self.progress['completed']:
                    continue

                # 检查对应的处理目录是否存在（可能已经处理过）
                relative_path = img_path.relative_to(self.source_dir)
                result_dir = Path('./results') / relative_path.stem
                if result_dir.exists() and any(result_dir.iterdir()):
                    self.mark_completed(img_path)
                    continue

                pending.append(img_path)

        return sorted(pending)

    def mark_completed(self, image_path):
        """标记图片为已处理"""
        image_path = str(Path(image_path).resolve())
        if image_path not in self.progress['completed']:
            self.progress['completed'].append(image_path)
            self._save_progress()

    def mark_failed(self, image_path, reason=''):
        """标记图片处理失败"""
        image_path = str(Path(image_path).resolve())
        self.progress['failed'].append({
            'path': image_path,
            'reason': reason,
        })
        self._save_progress()

    def move_to_processed(self, image_path):
        """移动已处理的图片到processed目录"""
        try:
            src = Path(image_path).resolve()
            dst = self.processed_dir / src.name

            # 处理重名
            counter = 1
            while dst.exists():
                stem = src.stem
                dst = self.processed_dir / f"{stem}_{counter}{src.suffix}"
                counter += 1

            shutil.move(str(src), str(dst))
            return dst

        except Exception as e:
            print(f"[QueueManager] 移动文件失败: {e}")
            return None

    def get_stats(self):
        """获取统计信息"""
        pending = self.get_pending_images()
        return {
            'pending': len(pending),
            'completed': len(self.progress['completed']),
            'failed': len(self.progress['failed']),
        }
