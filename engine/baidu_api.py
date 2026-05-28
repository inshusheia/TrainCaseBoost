#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
百度识图逆向接口引擎
通过分析百度识图的上传接口和相似图API实现
"""

import requests
import re
import json
import time
import random
import os
from urllib.parse import unquote


class BaiduAPIEngine:
    """百度识图API引擎（逆向接口）"""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.0.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/javascript, */*; q=0.01',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'X-Requested-With': 'XMLHttpRequest',
            'Origin': 'https://graph.baidu.com',
            'Referer': 'https://graph.baidu.com/pcpage/index?tpl_from=pc',
        })
        self.last_request_time = 0
        self.enabled = True

    def _rate_limit(self, min_delay=2, max_delay=5):
        """请求频率限制"""
        elapsed = time.time() - self.last_request_time
        if elapsed < min_delay:
            sleep_time = random.uniform(min_delay - elapsed, max_delay - elapsed)
            time.sleep(max(0, sleep_time))
        self.last_request_time = time.time()

    def _extract_params(self, url):
        """从URL中提取参数"""
        params = {}
        patterns = [
            (r'session_id=([^&]+)', 'session_id'),
            (r'sign=([^&]+)', 'sign'),
            (r'tk=([^&]+)', 'tk'),
        ]
        for pattern, key in patterns:
            match = re.search(pattern, url)
            if match:
                params[key] = unquote(match.group(1))
        return params

    def search_by_image(self, image_path, max_results=100):
        """
        以图搜图主函数
        :param image_path: 本地图片路径
        :param max_results: 最大结果数量
        :return: [{'url': '图片URL', 'thumb': '缩略图URL'}, ...]
        """
        if not self.enabled:
            return None

        try:
            # Step 1: 上传图片
            upload_result = self._upload_image(image_path)
            if not upload_result:
                return None

            # Step 2: 获取搜索结果页参数
            result_url = upload_result.get('url', '')
            if not result_url:
                return None

            # 解码URL
            result_url = result_url.replace('\\u0026', '&')

            # Step 3: 访问结果页获取session等参数
            params = self._extract_params(result_url)
            if not params.get('session_id'):
                return None

            # Step 4: 获取相似图片列表
            images = self._fetch_similar_images(params, max_results)
            return images

        except Exception as e:
            print(f"[API引擎] 搜索失败: {e}")
            return None

    def _upload_image(self, image_path):
        """上传图片到百度"""
        self._rate_limit(3, 6)

        url = f"https://graph.baidu.com/upload?uptime={int(time.time()*1000)}"

        # 准备文件
        filename = os.path.basename(image_path)
        with open(image_path, 'rb') as f:
            files = {'image': (filename, f, 'image/jpeg')}
            data = {
                'image_source': 'PC_UPLOAD_SEARCH_FILE',
                'sdkversion': '1.0.0',
            }

            try:
                resp = self.session.post(url, files=files, data=data, timeout=30)
                result = resp.json()

                if result.get('status') == 0:
                    return result.get('data', {})
                else:
                    print(f"[API引擎] 上传失败: {result.get('msg', 'unknown')}")
                    return None

            except Exception as e:
                print(f"[API引擎] 上传异常: {e}")
                return None

    def _fetch_similar_images(self, params, max_results):
        """获取相似图片列表"""
        all_images = []
        page = 1

        while len(all_images) < max_results:
            self._rate_limit(2, 4)

            # 构建API URL
            api_url = (
                f"https://graph.baidu.com/ajax/pcsimi?"
                f"carousel=503&"
                f"entrance=GENERAL&"
                f"extUiData[isLogoShow]=1&"
                f"inspire=general_pc&"
                f"limit=30&"
                f"next={page}&"
                f"render_type=card&"
                f"session_id={params.get('session_id', '')}&"
                f"sign={params.get('sign', '')}&"
                f"tk={params.get('tk', '')}&"
                f"tpl_from=pc"
            )

            try:
                resp = self.session.get(api_url, timeout=15)
                data = resp.json()

                if data.get('status') != 0:
                    break

                cards = data.get('data', {}).get('cards', [])
                if not cards:
                    break

                # 提取图片
                found_new = False
                for card in cards:
                    simi_list = card.get('data', {}).get('simi_list', [])
                    for item in simi_list:
                        img_url = item.get('imgUrl', '')
                        if img_url:
                            all_images.append({
                                'url': img_url,
                                'thumb': item.get('thumbUrl', img_url),
                            })
                            found_new = True

                            if len(all_images) >= max_results:
                                break

                    if len(all_images) >= max_results:
                        break

                if not found_new:
                    break

                page += 1

                # 每5页休息一下
                if page % 5 == 0:
                    time.sleep(random.uniform(5, 8))

            except Exception as e:
                print(f"[API引擎] 获取列表异常: {e}")
                break

        return all_images[:max_results]

    def download_image(self, img_info, save_path):
        """
        下载单张图片
        :param img_info: {'url': '图片URL', ...}
        :param save_path: 保存路径
        :return: bool
        """
        url = img_info.get('url', '')
        if not url:
            return False

        # 确保协议头
        if url.startswith('//'):
            url = 'https:' + url

        try:
            headers = {
                'User-Agent': self.session.headers['User-Agent'],
                'Referer': 'https://graph.baidu.com/',
                'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
            }

            resp = self.session.get(url, headers=headers, timeout=15, stream=True)

            if resp.status_code != 200:
                return False

            # 检查内容类型
            content_type = resp.headers.get('Content-Type', '')
            if 'text/html' in content_type:
                return False

            # 确定扩展名
            ext = 'jpg'
            if 'png' in content_type:
                ext = 'png'
            elif 'gif' in content_type:
                ext = 'gif'
            elif 'webp' in content_type:
                ext = 'webp'

            # 保存
            content = b''
            for chunk in resp.iter_content(chunk_size=8192):
                if chunk:
                    content += chunk

            # 最小大小检查
            if len(content) < 1024:
                return False

            # 确保路径有扩展名
            if not save_path.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
                save_path = f"{save_path}.{ext}"

            with open(save_path, 'wb') as f:
                f.write(content)

            return True

        except Exception as e:
            return False
