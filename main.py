#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
百度以图搜图爬虫 - 主程序
支持双引擎：逆向API + Selenium兜底
"""

import os
import sys
import time
import random
import shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine import BaiduAPIEngine, BaiduSeleniumEngine
from utils import QueueManager, Deduplicator


class ReverseImageSpider:
    """百度以图搜图爬虫"""

    def __init__(self, max_results=100, max_workers=3, source_dir='./source_images'):
        self.max_results = max_results
        self.max_workers = max_workers

        # 目录配置
        self.base_dir = Path(__file__).parent
        self.source_dir = Path(source_dir)
        self.processed_dir = self.base_dir / 'processed'
        self.results_dir = self.base_dir / 'results'

        # 确保目录存在
        self.source_dir.mkdir(exist_ok=True)
        self.processed_dir.mkdir(exist_ok=True)
        self.results_dir.mkdir(exist_ok=True)

        # 初始化组件
        self.queue = QueueManager(
            source_dir=self.source_dir,
            processed_dir=self.processed_dir,
            progress_file=self.base_dir / 'progress.json'
        )
        self.deduplicator = Deduplicator(cache_file=self.base_dir / 'dedup_cache.json')

        # 初始化引擎（只使用Selenium引擎，API引擎已失效）
        self.api_engine = BaiduAPIEngine()
        self.api_engine.enabled = False  # 禁用API引擎
        self.selenium_engine = BaiduSeleniumEngine()

        # 统计
        self.stats = {
            'processed': 0,
            'success': 0,
            'failed': 0,
            'downloaded': 0,
        }

    def search_by_image(self, image_path):
        """
        以图搜图（双引擎自动切换）
        :return: [{'url': '...', 'thumb': '...'}, ...] 或 None
        """
        image_path = str(image_path)

        # 先尝试API引擎
        if self.api_engine.enabled:
            print(f"  [搜索] 使用API引擎...")
            results = self.api_engine.search_by_image(image_path, self.max_results)
            if results:
                return results
            print(f"  [搜索] API引擎失败，尝试Selenium引擎...")

        # 降级到Selenium引擎
        if self.selenium_engine.enabled:
            print(f"  [搜索] 使用Selenium引擎...")
            return self.selenium_engine.search_by_image(image_path, self.max_results)

        print(f"  [搜索] 所有引擎均不可用")
        return None

    def download_images(self, image_infos, output_dir, source_name):
        """
        批量下载图片
        :param image_infos: 图片信息列表
        :param output_dir: 输出目录
        :param source_name: 源图片名称（用于命名）
        :return: 成功下载数量
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        success_count = 0

        # 选择引擎下载（优先使用API引擎，速度更快）
        engine = self.api_engine if self.api_engine.enabled else self.selenium_engine

        for idx, img_info in enumerate(image_infos, 1):
            # 检查URL是否已下载
            url = img_info.get('url', '')
            if self.deduplicator.is_url_downloaded(url):
                continue

            # 生成文件名
            filename = f"{idx:04d}_{source_name[:20]}.jpg"
            save_path = output_dir / filename

            # 下载
            if engine.download_image(img_info, str(save_path)):
                # 检查内容去重
                if self.deduplicator.check_and_add(url, str(save_path)):
                    # 重复文件，删除
                    save_path.unlink(missing_ok=True)
                else:
                    success_count += 1
                    self.stats['downloaded'] += 1
                    print(f"    [下载OK] {filename}")

                # 随机延时
                time.sleep(random.uniform(0.5, 1.5))
            else:
                print(f"    [下载Fail] {filename}")

        return success_count

    def process_single_image(self, image_path):
        """
        处理单张源图片
        """
        image_path = Path(image_path)
        source_name = image_path.stem

        print(f"\n{'='*60}")
        print(f"[处理] {source_name}")
        print(f"{'='*60}")

        self.stats['processed'] += 1

        # 1. 以图搜图
        search_results = self.search_by_image(image_path)

        if not search_results:
            print(f"  [失败] 未找到相似图片")
            self.queue.mark_failed(image_path, '搜索失败')
            self.stats['failed'] += 1
            return False

        print(f"  [成功] 找到 {len(search_results)} 张相似图片")

        # 2. 创建结果目录
        result_dir = self.results_dir / source_name
        result_dir.mkdir(exist_ok=True)

        # 3. 下载图片
        print(f"  [下载] 开始下载...")
        downloaded = self.download_images(search_results, result_dir, source_name)
        print(f"  [完成] 成功下载 {downloaded} 张图片")

        # 4. 标记完成并移动源文件
        self.queue.mark_completed(image_path)
        self.queue.move_to_processed(image_path)

        self.stats['success'] += 1

        # 5. 批次休息（每处理10张长休息）
        if self.stats['processed'] % 10 == 0:
            rest_time = random.uniform(30, 60)
            print(f"\n[休息] 已处理10张，休息 {rest_time:.0f} 秒...")
            time.sleep(rest_time)

        return True

    def run(self):
        """
        主运行循环
        """
        print("="*70)
        print(" 百度以图搜图爬虫 - 双引擎版 ")
        print("="*70)
        print()

        # 检查引擎状态
        print("[引擎状态]")
        print(f"  API引擎: {'可用' if self.api_engine.enabled else '不可用'}")
        print(f"  Selenium引擎: {'可用' if self.selenium_engine.enabled else '不可用'}")
        print()

        if not self.api_engine.enabled and not self.selenium_engine.enabled:
            print("[错误] 没有可用的引擎，请检查配置")
            return

        # 获取待处理图片
        pending = self.queue.get_pending_images()
        stats = self.queue.get_stats()

        print("[队列状态]")
        print(f"  待处理: {stats['pending']} 张")
        print(f"  已完成: {stats['completed']} 张")
        print(f"  失败: {stats['failed']} 张")
        print()

        if not pending:
            print("[提示] 没有待处理的图片")
            print(f"  请将图片放入: {self.source_dir}")
            return

        print(f"[开始] 处理 {len(pending)} 张图片，每张最多爬 {self.max_results} 张结果")
        print(f"  结果保存到: {self.results_dir}")
        print()

        # 主循环
        try:
            for img_path in pending:
                try:
                    self.process_single_image(img_path)
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    print(f"[错误] 处理失败: {e}")
                    self.queue.mark_failed(img_path, str(e))
                    self.stats['failed'] += 1

                # 处理间延时
                time.sleep(random.uniform(3, 6))

        except KeyboardInterrupt:
            print("\n\n[中断] 用户手动停止")

        # 输出统计
        print()
        print("="*70)
        print(" 统计报告 ")
        print("="*70)
        print(f"  处理源图片: {self.stats['processed']} 张")
        print(f"  成功: {self.stats['success']} 张")
        print(f"  失败: {self.stats['failed']} 张")
        print(f"  下载相似图: {self.stats['downloaded']} 张")
        print()
        print(f"  结果目录: {self.results_dir}")
        print(f"  已处理源图片: {self.processed_dir}")
        print("="*70)


def main():
    """
    主入口
    """
    spider = ReverseImageSpider(
        max_results=100,  # 每张源图片最多爬多少张相似图
        max_workers=3,    # 并发下载数
    )

    spider.run()


if __name__ == '__main__':
    main()
