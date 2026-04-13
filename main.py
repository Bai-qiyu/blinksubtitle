#!/usr/bin/env python3
"""
Blink字幕 - AutoSubtitleCapture
自动截图微软实时字幕，配合Umi-OCR + Ollama实现双语字幕
"""

import sys
import os
import argparse
from gooey import Gooey, GooeyParser

# 添加当前目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from screen_capture import ScreenCapture

@Gooey(
    program_name="Blink字幕",
    program_description="自动截图微软实时字幕，配合Umi-OCR + Ollama实现双语字幕",
    default_size=(800, 600),
    navigation="TABBED",
    show_stop_warning=False
)
def main():
    """主程序入口"""
    parser = GooeyParser(description="自动截图微软实时字幕")
    
    # 添加标签页
    capture_tab = parser.add_argument_group('截图设置', gooey_options={'show_border': True})
    
    capture_tab.add_argument('--action', 
                           choices=['single:单次截图', 'timed:定时截图'],
                           default='single:单次截图',
                           help='选择截图类型',
                           widget='Dropdown')
    
    capture_tab.add_argument('--interval',
                           type=float,
                           default=5.0,
                           help='定时截图间隔（秒）',
                           widget='DecimalField')
    
    capture_tab.add_argument('--output_dir',
                           type=str,
                           default='screenshots',
                           help='截图保存目录',
                           widget='DirChooser')
    
    region_group = capture_tab.add_argument_group('区域选择', gooey_options={'show_border': True})
    
    region_group.add_argument('--region_option',
                            choices=['select_new:重新选择区域', 'use_saved:使用已保存区域'],
                            default='select_new:重新选择区域',
                            help='选择区域处理方式',
                            widget='Dropdown')
    
    args = parser.parse_args()
    
    # 创建截图器实例
    capture = ScreenCapture()
    
    # 处理区域选择
    if 'select_new' in args.region_option:
        # 重新选择区域
        print("重新选择截图区域...")
        capture.select_region(visual_mode=True)
    elif 'use_saved' in args.region_option and capture.region:
        # 使用已保存的区域
        print(f"使用已保存的区域配置：{capture.region.width}x{capture.region.height}")
    elif not capture.region:
        # 首次使用，需要选择区域
        print("请选择截图区域...")
        capture.select_region(visual_mode=True)
    
    if not capture.region:
        print("未选择截图区域，程序退出")
        return
    
    # 根据GUI选择执行相应操作
    if 'single' in args.action:
        # 单次截图
        print("正在截图...")
        img = capture.capture_single()
        if img:
            timestamp = capture._save_screenshot(img)
            print(f"截图已保存到 {args.output_dir}")
        else:
            print("截图失败")
    
    elif 'timed' in args.action:
        # 定时截图
        capture.set_interval(args.interval)
        capture.set_output_dir(args.output_dir)
        
        print(f"开始定时截图，间隔：{args.interval}秒，输出目录：{args.output_dir}")
        if capture.start_capture(args.interval, args.output_dir):
            print("定时截图已启动，按Ctrl+C停止...")
            try:
                while capture.is_capturing:
                    import time
                    time.sleep(1)
            except KeyboardInterrupt:
                capture.stop_capture()
                print("定时截图已停止")
    

    
    # 显示最终状态
    status = capture.get_status()
    print("\n最终状态：")
    print(f"  截图状态：{'运行中' if status['is_capturing'] else '停止'}")
    print(f"  截图间隔：{status['interval']}秒")
    print(f"  输出目录：{status['output_dir']}")
    print(f"  截图数量：{status['capture_count']}")
    if status['region']:
        print(f"  截图区域：{status['region']['width']}x{status['region']['height']}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n程序被用户中断")
    except Exception as e:
        print(f"程序出错：{e}")
    input("按回车键退出...")