#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
百度识图Selenium引擎（兜底方案）
当逆向接口失效时使用浏览器模拟
"""

import time
import random
import os
from urllib.parse import quote


class BaiduSeleniumEngine:
    """百度识图Selenium引擎"""

    def __init__(self):
        self.driver = None
        self.enabled = False
        self._try_init_driver()

    def _try_init_driver(self):
        """尝试初始化浏览器"""
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            from selenium.webdriver.chrome.service import Service
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC

            self.By = By
            self.WebDriverWait = WebDriverWait
            self.EC = EC

            chrome_options = Options()
            # 无头模式（可选，调试时可注释）
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--window-size=1920,1080')

            # 反检测
            chrome_options.add_experimental_option('excludeSwitches', ['enable-automation'])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            chrome_options.add_argument('--disable-blink-features=AutomationControlled')

            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
                'source': 'Object.defineProperty(navigator, "webdriver", {get: () => undefined})'
            })

            self.enabled = True
            print("[Selenium引擎] 浏览器初始化成功")

        except Exception as e:
            print(f"[Selenium引擎] 初始化失败: {e}")
            print("请确保已安装: pip install selenium")
            self.enabled = False

    def __del__(self):
        """关闭浏览器"""
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass

    def search_by_image(self, image_path, max_results=100):
        """
        以图搜图主函数
        """
        if not self.enabled or not self.driver:
            return None

        try:
            # 访问百度识图首页
            self.driver.get('https://graph.baidu.com/pcpage/index?tpl_from=pc')
            time.sleep(random.uniform(2, 3))

            # 找到上传输入框并上传图片
            file_input = self.driver.find_element(self.By.CSS_SELECTOR, 'input[type="file"]')
            file_input.send_keys(os.path.abspath(image_path))

            # 等待上传完成并跳转
            time.sleep(random.uniform(3, 5))

            # 获取当前URL（包含搜索结果）
            current_url = self.driver.current_url
            print(f"[Selenium引擎] 搜索结果页: {current_url[:80]}...")

            # 提取相似图片
            images = self._extract_images(max_results)
            return images

        except Exception as e:
            print(f"[Selenium引擎] 搜索失败: {e}")
            return None

    def _extract_images(self, max_results):
        """从页面提取搜索结果中的相似图片"""
        images = []
        last_count = 0
        no_change_count = 0
        max_scrolls = 20  # 最大滚动次数，防止无限循环
        scroll_count = 0

        while len(images) < max_results and scroll_count < max_scrolls:
            try:
                # 使用更精确的选择器：搜索结果中的卡片图片
                img_elements = self.driver.find_elements(
                    self.By.CSS_SELECTOR,
                    'img[datatype], img[data-objurl], img[data-url], .img-container img, .sim-item img'
                )

                # 如果没找到，尝试备选选择器
                if not img_elements:
                    img_elements = self.driver.find_elements(
                        self.By.CSS_SELECTOR,
                        '.graph-similar-list img, .similar-img img, [class*="sim"] img'
                    )

                # 提取URL - 优先使用 data-objurl/data-url（原始图片URL）
                for img in img_elements:
                    try:
                        # 优先获取原始图片URL
                        src = (img.get_attribute('data-objurl') or
                               img.get_attribute('data-url') or
                               img.get_attribute('src') or
                               img.get_attribute('data-src'))

                        if not src or src in [i['url'] for i in images]:
                            continue

                        # 过滤掉无效URL（图标、占位图等）
                        if any(x in src.lower() for x in ['logo', 'icon', 'placeholder', 'loading', 'blank']):
                            continue

                        # 过滤掉百度自己的资源URL
                        if 'graph.baidu.com/static' in src or 'gips1.baidu.com' in src:
                            continue

                        images.append({
                            'url': src,
                            'thumb': src,
                        })

                        if len(images) >= max_results:
                            break
                    except:
                        continue

                # 检查是否还有新图片
                if len(images) == last_count:
                    no_change_count += 1
                    if no_change_count >= 3:
                        break
                else:
                    no_change_count = 0
                    last_count = len(images)

                scroll_count += 1

                # 滚动加载更多
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(random.uniform(2, 3))

                # 尝试点击"加载更多"
                try:
                    load_more = self.driver.find_element(
                        self.By.XPATH,
                        "//span[contains(text(), '加载更多')] | //a[contains(text(), '更多')] | //div[contains(text(), '更多')]"
                    )
                    load_more.click()
                    time.sleep(random.uniform(2, 4))
                    no_change_count = 0  # 点击加载更多后重置计数
                except:
                    pass

            except Exception as e:
                print(f"[Selenium引擎] 提取图片异常: {e}")
                break

        print(f"[Selenium引擎] 共提取到 {len(images)} 张图片")
        return images[:max_results]

    def download_image(self, img_info, save_path):
        """
        下载单张图片（复用requests，不用浏览器）
        """
        import requests

        url = img_info.get('url', '')
        if not url:
            return False

        if url.startswith('//'):
            url = 'https:' + url

        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Referer': 'https://graph.baidu.com/',
                'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
            }

            resp = requests.get(url, headers=headers, timeout=15, stream=True)

            if resp.status_code != 200:
                return False

            content_type = resp.headers.get('Content-Type', '')
            if 'text/html' in content_type:
                return False

            ext = 'jpg'
            if 'png' in content_type:
                ext = 'png'
            elif 'gif' in content_type:
                ext = 'gif'
            elif 'webp' in content_type:
                ext = 'webp'

            content = b''
            for chunk in resp.iter_content(chunk_size=8192):
                if chunk:
                    content += chunk

            if len(content) < 1024:
                return False

            if not save_path.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
                save_path = f"{save_path}.{ext}"

            with open(save_path, 'wb') as f:
                f.write(content)

            return True

        except Exception as e:
            return False
