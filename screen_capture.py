"""
屏幕截图模块
功能：定时截图指定区域，支持鼠标拖拽选择区域和自动保存
"""

import json
import os
import time
import threading
import tkinter as tk
from datetime import datetime
from typing import Optional, Dict, Any, Tuple
from dataclasses import dataclass
from pathlib import Path

from PIL import Image
from pynput import mouse, keyboard

try:
    import mss
    MSS_AVAILABLE = True
except ImportError:
    MSS_AVAILABLE = False
    from PIL import ImageGrab


@dataclass
class Region:
    """截图区域"""
    left: int
    top: int
    width: int
    height: int

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height

    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            'left': self.left,
            'top': self.top,
            'width': self.width,
            'height': self.height
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'Region':
        """从字典创建Region对象"""
        return cls(
            left=data['left'],
            top=data['top'],
            width=data['width'],
            height=data['height']
        )


class VisualRegionSelector:
    """可视化区域选择器"""
    
    def __init__(self):
        self.root = None
        self.canvas = None
        self.overlay = None
        self.selection_rect = None
        self.handles = []
        self.info_label = None
        
        self.start_x = 0
        self.start_y = 0
        self.current_x = 0
        self.current_y = 0
        self.is_dragging = False
        self.is_resizing = False
        self.resize_handle = None
        
        self.selected_region = None
        self.selection_complete = False
        self.cancelled = False
    
    def get_screen_size(self) -> Tuple[int, int]:
        """获取屏幕尺寸"""
        root = tk.Tk()
        width = root.winfo_screenwidth()
        height = root.winfo_screenheight()
        root.destroy()
        return width, height
    
    def create_overlay(self) -> None:
        """创建半透明覆盖层"""
        screen_width, screen_height = self.get_screen_size()
        
        self.root = tk.Tk()
        
        # Windows兼容性设置
        try:
            self.root.attributes('-fullscreen', True)
            self.root.attributes('-topmost', True)
            self.root.attributes('-alpha', 0.3)  # 半透明
        except Exception as e:
            print(f"窗口属性设置失败，使用普通窗口模式: {e}")
            # 如果全屏模式失败，使用普通窗口
            self.root.geometry(f"{screen_width}x{screen_height}+0+0")
        
        self.root.configure(bg='black')
        
        # 创建画布
        self.canvas = tk.Canvas(
            self.root, 
            width=screen_width, 
            height=screen_height,
            highlightthickness=0,
            bg='black'
        )
        self.canvas.pack()
        
        # 绑定事件
        self.canvas.bind('<Button-1>', self.on_mouse_down)
        self.canvas.bind('<B1-Motion>', self.on_mouse_drag)
        self.canvas.bind('<ButtonRelease-1>', self.on_mouse_up)
        self.root.bind('<KeyPress>', self.on_key_press)
        self.root.focus_set()
        
        # 创建信息标签
        self.info_label = tk.Label(
            self.root,
            text="点击并拖动选择区域，按Enter确认，ESC取消",
            font=('Arial', 12),
            bg='black',
            fg='white',
            bd=2,
            relief='solid'
        )
        self.info_label.place(x=10, y=10)
    
    def on_mouse_down(self, event: tk.Event) -> None:
        """鼠标按下事件"""
        self.start_x = event.x
        self.start_y = event.y
        self.current_x = event.x
        self.current_y = event.y
        
        # 检查是否点击了调整手柄
        if self.selection_rect:
            handle_idx = self.get_handle_at(event.x, event.y)
            if handle_idx is not None:
                self.is_resizing = True
                self.resize_handle = handle_idx
                return
        
        self.is_dragging = True
        self.create_selection_rect()
    
    def on_mouse_drag(self, event: tk.Event) -> None:
        """鼠标拖动事件"""
        self.current_x = event.x
        self.current_y = event.y
        
        if self.is_resizing:
            self.resize_selection(event.x, event.y)
        elif self.is_dragging:
            self.update_selection_rect()
        
        self.update_info_label()
    
    def on_mouse_up(self, event: tk.Event) -> None:
        """鼠标释放事件"""
        if self.is_dragging or self.is_resizing:
            self.is_dragging = False
            self.is_resizing = False
            self.resize_handle = None
            
            # 创建调整手柄
            self.create_resize_handles()
    
    def on_key_press(self, event: tk.Event) -> None:
        """键盘事件"""
        if event.keysym == 'Return':  # Enter键确认
            if self.selection_rect:
                coords = self.canvas.coords(self.selection_rect)
                if len(coords) == 4:
                    left = int(coords[0])
                    top = int(coords[1])
                    width = int(coords[2] - coords[0])
                    height = int(coords[3] - coords[1])
                    
                    if width > 10 and height > 10:  # 最小尺寸检查
                        self.selected_region = Region(left, top, width, height)
                        self.selection_complete = True
                        self.root.quit()
        elif event.keysym == 'Escape':  # ESC键取消
            self.cancelled = True
            self.root.quit()
    
    def create_selection_rect(self) -> None:
        """创建选择矩形"""
        if self.selection_rect:
            self.canvas.delete(self.selection_rect)
            self.selection_rect = None
        
        self.selection_rect = self.canvas.create_rectangle(
            self.start_x, self.start_y, self.start_x, self.start_y,
            outline='red', width=2, dash=(4, 2)
        )
    
    def update_selection_rect(self) -> None:
        """更新选择矩形"""
        if self.selection_rect:
            self.canvas.coords(
                self.selection_rect,
                self.start_x, self.start_y, self.current_x, self.current_y
            )
    
    def create_resize_handles(self) -> None:
        """创建调整手柄"""
        # 清除旧的手柄
        for handle in self.handles:
            self.canvas.delete(handle)
        self.handles.clear()
        
        if not self.selection_rect:
            return
        
        coords = self.canvas.coords(self.selection_rect)
        if len(coords) != 4:
            return
        
        left, top, right, bottom = coords
        
        # 8个调整手柄的位置
        handle_positions = [
            (left, top),           # 左上
            ((left + right) / 2, top),  # 上中
            (right, top),          # 右上
            (right, (top + bottom) / 2),  # 右中
            (right, bottom),       # 右下
            ((left + right) / 2, bottom),  # 下中
            (left, bottom),        # 左下
            (left, (top + bottom) / 2)   # 左中
        ]
        
        # 创建手柄
        for x, y in handle_positions:
            handle = self.canvas.create_rectangle(
                x-3, y-3, x+3, y+3,
                outline='yellow', fill='yellow', width=1
            )
            self.handles.append(handle)
    
    def get_handle_at(self, x: int, y: int) -> Optional[int]:
        """获取指定位置的手柄索引"""
        for i, handle in enumerate(self.handles):
            coords = self.canvas.coords(handle)
            if len(coords) == 4:
                h_left, h_top, h_right, h_bottom = coords
                if h_left <= x <= h_right and h_top <= y <= h_bottom:
                    return i
        return None
    
    def resize_selection(self, x: int, y: int) -> None:
        """调整选择区域大小"""
        if not self.selection_rect:
            return
        
        coords = self.canvas.coords(self.selection_rect)
        if len(coords) != 4:
            return
        
        left, top, right, bottom = coords
        
        # 根据手柄位置调整对应边
        if self.resize_handle == 0:  # 左上
            left, top = x, y
        elif self.resize_handle == 1:  # 上中
            top = y
        elif self.resize_handle == 2:  # 右上
            right, top = x, y
        elif self.resize_handle == 3:  # 右中
            right = x
        elif self.resize_handle == 4:  # 右下
            right, bottom = x, y
        elif self.resize_handle == 5:  # 下中
            bottom = y
        elif self.resize_handle == 6:  # 左下
            left, bottom = x, y
        elif self.resize_handle == 7:  # 左中
            left = x
        
        # 确保坐标有效
        left = max(0, min(left, right))
        top = max(0, min(top, bottom))
        right = max(left, right)
        bottom = max(top, bottom)
        
        self.canvas.coords(self.selection_rect, left, top, right, bottom)
        self.create_resize_handles()
    
    def update_info_label(self) -> None:
        """更新信息标签"""
        if self.selection_rect:
            coords = self.canvas.coords(self.selection_rect)
            if len(coords) == 4:
                left, top, right, bottom = coords
                width = int(right - left)
                height = int(bottom - top)
                info_text = f"区域: ({int(left)}, {int(top)}) - {width}x{height} | 按Enter确认，ESC取消"
                self.info_label.config(text=info_text)
    
    def select_region(self) -> Optional[Region]:
        """启动可视化区域选择"""
        self.create_overlay()
        self.root.mainloop()
        
        # 确保窗口被销毁
        if self.root:
            self.root.destroy()
        
        if self.cancelled:
            print("区域选择已取消")
            return None
        
        if self.selection_complete and self.selected_region:
            print(f"区域选择成功：{self.selected_region.left},{self.selected_region.top} {self.selected_region.width}x{self.selected_region.height}")
            
            # 显示选择区域标记
            self.show_selection_marker()
            
            return self.selected_region
        
        return None
    
    def show_selection_marker(self) -> None:
        """显示选择区域标记"""
        if not self.selected_region:
            return
        
        marker_root = tk.Tk()
        marker_root.attributes('-topmost', True)
        marker_root.overrideredirect(True)  # 无边框窗口
        marker_root.attributes('-alpha', 0.8)  # 半透明
        marker_root.configure(bg='red')
        
        # 设置窗口位置和大小
        marker_root.geometry(f"{self.selected_region.width}x{self.selected_region.height}+{self.selected_region.left}+{self.selected_region.top}")
        
        # 创建标记标签
        marker_label = tk.Label(
            marker_root,
            text=f"截图区域\n{self.selected_region.width}x{self.selected_region.height}",
            font=('Arial', 10, 'bold'),
            bg='red',
            fg='white',
            justify='center'
        )
        marker_label.pack(expand=True)
        
        # 3秒后自动关闭标记
        marker_root.after(3000, marker_root.destroy)
        marker_root.mainloop()


class ScreenCapture:
    """字幕截图类"""

    def __init__(self, config_file: str = 'config.json'):
        """
        初始化截图器
        
        Args:
            config_file: 配置文件路径
        """
        self.config_file = config_file
        self.region: Optional[Region] = None
        self.output_dir: str = './subtitles/'  # 默认保存到subtitles文件夹
        self.interval: float = 2.0  # 默认截图间隔2秒（适合字幕更新频率）
        self.is_capturing: bool = False
        self.capture_thread: Optional[threading.Thread] = None
        self.capture_count: int = 0
        
        # 加载配置
        self._load_config()

    def _load_config(self) -> None:
        """加载配置文件"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                
                if 'region' in config and config['region'] is not None:
                    self.region = Region.from_dict(config['region'])
                
                if 'output_dir' in config and config['output_dir'] is not None:
                    self.output_dir = config['output_dir']
                
                if 'interval' in config and config['interval'] is not None:
                    self.interval = config['interval']
                
                if self.region:
                    print(f"配置加载成功：区域 {self.region.left},{self.region.top} {self.region.width}x{self.region.height}, 输出目录 {self.output_dir}, 间隔 {self.interval}秒")
                else:
                    print(f"配置加载成功：无区域配置，输出目录 {self.output_dir}, 间隔 {self.interval}秒")
            else:
                print("配置文件不存在，将使用默认配置")
        except Exception as e:
            print(f"加载配置失败：{e}")

    def _save_config(self) -> None:
        """保存配置到文件"""
        try:
            config = {
                'region': self.region.to_dict() if self.region else None,
                'output_dir': self.output_dir,
                'interval': self.interval
            }
            
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            print("配置已保存")
        except Exception as e:
            print(f"保存配置失败：{e}")

    def select_region(self, visual_mode: bool = True) -> None:
        """
        让用户选择截图区域
        
        Args:
            visual_mode: 是否使用可视化模式，默认为True
        """
        if visual_mode:
            print("启动可视化区域选择器...")
            print("点击并拖动鼠标选择区域，使用黄色手柄调整大小，按Enter确认，ESC取消")
            
            selector = VisualRegionSelector()
            selected_region = selector.select_region()
            
            if selected_region:
                self.region = selected_region
                self._save_config()
        else:
            print("请用鼠标拖拽选择截图区域...")
            print("点击并拖动鼠标选择区域，释放鼠标完成选择")
            print("按ESC键取消选择")
            
            self._start_region_selection()

    def _start_region_selection(self) -> None:
        """启动区域选择"""
        selection_data = {
            'start_x': 0, 'start_y': 0, 
            'end_x': 0, 'end_y': 0, 
            'selecting': False, 'completed': False,
            'cancelled': False
        }
        
        def on_click(x: int, y: int, button: mouse.Button, pressed: bool) -> None:
            if button == mouse.Button.left:
                if pressed:
                    # 鼠标按下，开始选择
                    selection_data['start_x'] = x
                    selection_data['start_y'] = y
                    selection_data['selecting'] = True
                    print(f"开始选择：({x}, {y})")
                    print("请拖动鼠标选择区域，然后释放鼠标完成选择")
                else:
                    # 鼠标释放，完成选择
                    if selection_data['selecting']:
                        selection_data['end_x'] = x
                        selection_data['end_y'] = y
                        selection_data['selecting'] = False
                        selection_data['completed'] = True
                        print(f"选择完成：({selection_data['start_x']}, {selection_data['start_y']}) -> ({x}, {y})")
                        return False  # 停止监听
        
        def on_move(x: int, y: int) -> None:
            if selection_data['selecting']:
                # 实时显示选择区域大小
                width = abs(x - selection_data['start_x'])
                height = abs(y - selection_data['start_y'])
                print(f"\r当前区域大小：{width}x{height}", end='', flush=True)
        
        def on_press(key: Any) -> None:
            # 按ESC键取消选择
            if hasattr(key, 'char') and key.char == '\x1b':  # ESC键
                selection_data['cancelled'] = True
                return False
        
        # 启动鼠标和键盘监听
        mouse_listener = mouse.Listener(on_click=on_click, on_move=on_move)
        keyboard_listener = keyboard.Listener(on_press=on_press)
        mouse_listener.start()
        keyboard_listener.start()
        
        # 等待选择完成或取消
        while not selection_data['completed'] and not selection_data['cancelled']:
            time.sleep(0.1)
        
        mouse_listener.stop()
        keyboard_listener.stop()
        
        # 处理选择结果
        if selection_data['cancelled']:
            print("\n区域选择已取消")
            return
        
        if selection_data['completed']:
            start_x, start_y = selection_data['start_x'], selection_data['start_y']
            end_x, end_y = selection_data['end_x'], selection_data['end_y']
            
            # 确保坐标正确（左上角到右下角）
            left = min(start_x, end_x)
            top = min(start_y, end_y)
            width = abs(end_x - start_x)
            height = abs(end_y - start_y)
            
            # 检查是否只是点击而没有拖动
            if width <= 10 and height <= 10:
                print("\n检测到只是点击而没有拖动，请重新选择区域")
                print("请点击并拖动鼠标来选择一个矩形区域")
                self.select_region()
            elif width > 10 and height > 10:  # 最小区域检查
                self.region = Region(left, top, width, height)
                self._save_config()
                print(f"\n区域选择成功：{left},{top} {width}x{height}")
            else:
                print("\n选择区域太小，请重新选择")
                self.select_region()

    def capture_single(self) -> Optional[Image.Image]:
        """
        单次截图
        
        Returns:
            PIL.Image对象，失败返回None
        """
        if not self.region:
            print("未选择截图区域，请先调用select_region()")
            return None
        
        try:
            # 使用mss或PIL进行截图
            if MSS_AVAILABLE:
                with mss.mss() as sct:
                    monitor = {
                        "left": self.region.left,
                        "top": self.region.top,
                        "width": self.region.width,
                        "height": self.region.height
                    }
                    screenshot = sct.grab(monitor)
                    img = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")
            else:
                img = ImageGrab.grab(bbox=(
                    self.region.left,
                    self.region.top,
                    self.region.right,
                    self.region.bottom
                ))
            
            return img
                
        except Exception as e:
            print(f"截图失败：{e}")
            return None

    def _capture_loop(self) -> None:
        """定时截图循环"""
        while self.is_capturing:
            try:
                img = self.capture_single()
                if img:
                    self._save_screenshot(img)
                
                # 等待指定间隔
                time.sleep(self.interval)
            except Exception as e:
                print(f"截图循环出错：{e}")
                time.sleep(1)  # 出错后等待1秒再继续

    def _save_screenshot(self, img: Image.Image) -> str:
        """保存截图文件"""
        try:
            # 确保输出目录存在
            Path(self.output_dir).mkdir(parents=True, exist_ok=True)
            
            # 生成文件名（更适合字幕场景）
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.capture_count += 1
            filename = f"subtitle_{timestamp}_{self.capture_count:06d}.png"
            filepath = os.path.join(self.output_dir, filename)
            
            # 保存图片
            img.save(filepath, 'PNG')
            print(f"字幕截图已保存：{filepath}")
            return filepath
            
        except Exception as e:
            print(f"保存截图失败：{e}")
            return ""

    def start_capture(self, interval: Optional[float] = None, output_dir: Optional[str] = None) -> bool:
        """
        开始定时截图
        
        Args:
            interval: 截图间隔（秒），None使用当前设置
            output_dir: 输出目录，None使用当前设置
            
        Returns:
            是否成功启动
        """
        if self.is_capturing:
            print("截图已在运行中")
            return False
        
        if not self.region:
            print("未选择截图区域，请先调用select_region()")
            return False
        
        # 更新设置
        if interval is not None:
            self.interval = max(0.1, interval)  # 最小间隔0.1秒
        
        if output_dir is not None:
            self.output_dir = output_dir
        
        # 保存配置
        self._save_config()
        
        # 重置计数器
        self.capture_count = 0
        
        # 启动截图线程
        self.is_capturing = True
        self.capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.capture_thread.start()
        
        print(f"定时截图已启动，间隔：{self.interval}秒，输出目录：{self.output_dir}")
        return True

    def stop_capture(self) -> None:
        """停止定时截图"""
        if not self.is_capturing:
            print("截图未在运行")
            return
        
        self.is_capturing = False
        
        if self.capture_thread and self.capture_thread.is_alive():
            self.capture_thread.join(timeout=2.0)
        
        print(f"字幕截图已停止，共截图 {self.capture_count} 张")
        if self.capture_count > 0:
            print(f"截图文件保存在：{self.output_dir}")
            print("下一步：使用Umi-OCR批量识别这些截图文件")

    def set_interval(self, interval: float) -> None:
        """设置截图间隔"""
        self.interval = max(0.1, interval)
        self._save_config()
        print(f"截图间隔已设置为：{self.interval}秒")

    def set_output_dir(self, output_dir: str) -> None:
        """设置输出目录"""
        self.output_dir = output_dir
        self._save_config()
        print(f"输出目录已设置为：{output_dir}")

    def get_status(self) -> Dict[str, Any]:
        """获取当前状态"""
        return {
            'is_capturing': self.is_capturing,
            'interval': self.interval,
            'output_dir': self.output_dir,
            'capture_count': self.capture_count,
            'region': self.region.to_dict() if self.region else None
        }


def main():
    """主函数，用于测试"""
    capture = ScreenCapture()
    
    # 总是让用户选择区域（测试可视化功能）
    print("=== 可视化区域选择测试 ===")
    print("注意：将使用可视化模式选择区域")
    capture.select_region(visual_mode=True)
    
    if capture.region:
        print("\n选择操作：")
        print("1. 单次截图")
        print("2. 开始定时截图")
        print("3. 设置截图间隔")
        print("4. 设置输出目录")
        print("5. 退出")
        
        while True:
            choice = input("\n请输入选择 (1-5): ").strip()
            
            if choice == '1':
                # 单次截图
                img = capture.capture_single()
                if img:
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    filename = f"single_screenshot_{timestamp}.png"
                    img.save(filename)
                    print(f"单次截图已保存：{filename}")
            
            elif choice == '2':
                # 开始/停止定时截图
                if not capture.is_capturing:
                    # 开始定时截图
                    interval_input = input(f"请输入截图间隔（默认{capture.interval}秒）: ").strip()
                    interval = float(interval_input) if interval_input else capture.interval
                    
                    output_dir_input = input(f"请输入输出目录（默认{capture.output_dir}）: ").strip()
                    output_dir = output_dir_input if output_dir_input else capture.output_dir
                    
                    capture.start_capture(interval, output_dir)
                    
                    input("定时截图已启动，按回车键停止...")
                    capture.stop_capture()
                else:
                    capture.stop_capture()
            
            elif choice == '3':
                # 设置截图间隔
                interval_input = input(f"当前间隔：{capture.interval}秒，请输入新间隔: ").strip()
                if interval_input:
                    try:
                        interval = float(interval_input)
                        capture.set_interval(interval)
                    except ValueError:
                        print("请输入有效的数字")
            
            elif choice == '4':
                # 设置输出目录
                output_dir_input = input(f"当前目录：{capture.output_dir}，请输入新目录: ").strip()
                if output_dir_input:
                    capture.set_output_dir(output_dir_input)
            
            elif choice == '5':
                # 退出
                if capture.is_capturing:
                    capture.stop_capture()
                print("程序退出")
                break
            
            else:
                print("无效选择，请输入1-5")


if __name__ == "__main__":
    main()