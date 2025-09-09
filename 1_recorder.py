# terminal_recorder.py
import requests
import time
import json
import argparse
import sys
from datetime import datetime
import threading
import os
import subprocess

class AudioRecorder:
    def __init__(self, server_url="http://8.133.23.0:5088", record_seconds=5, upload_endpoint="/upload_audio"):
        self.server_url = server_url
        self.upload_endpoint = upload_endpoint
        self.chunk = 1024
        self.channels = 1
        self.rate = 44100  # 改为44100Hz以匹配arecord命令
        self.record_seconds = record_seconds  # 可自定义录音时长
        self.device_id = "terminal_001"  # 设备唯一ID
        
        # 创建本地临时目录
        self.temp_dir = "temp_audio"
        if not os.path.exists(self.temp_dir):
            os.makedirs(self.temp_dir)
        
        print(f"初始化录音器:")
        print(f"  服务器地址: {self.server_url}")
        print(f"  上传路径: {self.upload_endpoint}")
        print(f"  录音时长: {self.record_seconds}秒")
        print(f"  设备ID: {self.device_id}")
        
    def record_audio(self):
        """使用arecord录制音频"""
        try:
            # 生成文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = os.path.join(self.temp_dir, f"audio_{timestamp}.wav")
            
            # 构建arecord命令 - 使用subprocess模块执行系统命令 [[0]](#__0)
            cmd = [
                'arecord',
                '-D', 'hw:1,0',           # 指定音频设备
                '-f', 'S16_LE',           # 16位小端格式
                '-r', '44100',            # 采样率44100Hz
                '-c', '1',                # 单声道
                '-d', str(self.record_seconds),  # 录制时长
                filename                  # 输出文件
            ]
            
            print(f"开始录音 ({self.record_seconds}秒)...")
            print(f"执行命令: {' '.join(cmd)}")
            
            # 执行录音命令 - 使用subprocess.run进行进程管理 [[2]](#__2)
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=self.record_seconds + 5)
            
            if result.returncode == 0:
                print("录音结束")
                
                # 检查文件是否存在且大小合理
                if os.path.exists(filename):
                    file_size = os.path.getsize(filename)
                    print(f"录音文件保存: {filename} ({file_size} bytes)")
                    
                    if file_size < 1000:  # 文件太小可能录音失败
                        print("警告: 录音文件过小，可能录音失败")
                        return None
                    
                    return filename
                else:
                    print("错误: 录音文件未生成")
                    return None
            else:
                print(f"录音命令执行失败: {result.stderr}")
                return None
                
        except FileNotFoundError:
            print("错误: 未找到arecord命令，请确保已安装alsa-utils")
            print("安装命令: sudo apt-get install alsa-utils")
            return None
        except subprocess.TimeoutExpired:
            print("错误: 录音命令超时")
            return None
        except Exception as e:
            print(f"录音错误: {e}")
            return None
    
    def upload_audio(self, filename):
        """上传音频到服务器的固定路径"""
        try:
            if not os.path.exists(filename):
                print(f"错误: 文件不存在 {filename}")
                return None
                
            with open(filename, 'rb') as f:
                files = {'audio': f}
                data = {
                    'device_id': self.device_id,
                    'timestamp': datetime.now().isoformat(),
                    'duration': self.record_seconds
                }
                
                # 使用固定的上传路径
                upload_url = f"{self.server_url}{self.upload_endpoint}"
                print(f"上传到: {upload_url}")
                
                response = requests.post(
                    upload_url,
                    files=files,
                    data=data,
                    timeout=30
                )
                
                if response.status_code == 200:
                    result = response.json()
                    print(f"✅ 上传成功: {result}")
                    return result
                else:
                    print(f"❌ 上传失败: HTTP {response.status_code}")
                    try:
                        error_msg = response.json()
                        print(f"错误详情: {error_msg}")
                    except:
                        print(f"响应内容: {response.text}")
                    return None
                    
        except requests.exceptions.Timeout:
            print("❌ 上传超时")
            return None
        except requests.exceptions.ConnectionError:
            print("❌ 连接服务器失败")
            return None
        except Exception as e:
            print(f"❌ 上传错误: {e}")
            return None
        # finally:
        #     # 删除本地文件
        #     if os.path.exists(filename):
        #         os.remove(filename)
        #         print(f"🗑️  删除本地文件: {filename}")
    
    def test_connection(self):
        """测试服务器连接"""
        try:
            test_url = f"{self.server_url}/api/stats"
            response = requests.get(test_url, timeout=10)
            if response.status_code == 200:
                print("✅ 服务器连接正常")
                return True
            else:
                print(f"⚠️  服务器响应异常: {response.status_code}")
                return False
        except Exception as e:
            print(f"❌ 服务器连接失败: {e}")
            return False
    
    def continuous_recording(self, interval=10):
        """连续录音模式"""
        print(f"\n🎙️  开始连续录音模式")
        print(f"录音间隔: {interval}秒")
        print(f"录音时长: {self.record_seconds}秒")
        print("按 Ctrl+C 停止录音\n")
        
        # 测试服务器连接
        if not self.test_connection():
            print("❌ 无法连接到服务器，请检查服务器地址和网络连接")
            return
        
        record_count = 0
        success_count = 0
        
        while True:
            try:
                record_count += 1
                print(f"\n--- 第 {record_count} 次录音 ---")
                
                # 录音
                filename = self.record_audio()
                
                if filename:
                    # 上传
                    result = self.upload_audio(filename)
                    
                    if result:
                        success_count += 1
                        print(f"🎯 检测结果: {result['prediction']} (置信度: {result['confidence']:.2f})")
                        print(f"📊 成功率: {success_count}/{record_count} ({success_count/record_count*100:.1f}%)")
                    else:
                        print("❌ 上传失败")
                else:
                    print("❌ 录音失败")
                
                # 等待下次录音
                print(f"⏳ 等待 {interval} 秒后进行下次录音...")
                time.sleep(interval)
                
            except KeyboardInterrupt:
                print(f"\n\n🛑 用户停止录音")
                print(f"📈 总计录音: {record_count} 次")
                print(f"📈 成功上传: {success_count} 次")
                break
            except Exception as e:
                print(f"❌ 录音过程错误: {e}")
                print("⏳ 5秒后重试...")
                time.sleep(5)
    
    def single_recording(self):
        """单次录音模式"""
        print(f"\n🎙️  单次录音模式 ({self.record_seconds}秒)")
        
        # 测试服务器连接
        if not self.test_connection():
            print("❌ 无法连接到服务器，请检查服务器地址和网络连接")
            return
        
        # 录音
        filename = self.record_audio()
        
        if filename:
            # 上传
            result = self.upload_audio(filename)
            
            if result:
                print(f"🎯 检测结果: {result['prediction']} (置信度: {result['confidence']:.2f})")
            else:
                print("❌ 上传失败")
        else:
            print("❌ 录音失败")

def main():
    parser = argparse.ArgumentParser(description='狗叫声录音客户端')
    parser.add_argument('--server', '-s', 
                       default="http://8.133.23.0:5088", 
                       help='服务器地址 (默认: http://8.133.23.0:5088)')
    parser.add_argument('--duration', '-d', 
                       type=int, default=5, 
                       help='录音时长(秒) (默认: 5秒)')
    parser.add_argument('--interval', '-i', 
                       type=int, default=15, 
                       help='录音间隔(秒) (默认: 15秒)')
    parser.add_argument('--device-id', 
                       default="terminal_001", 
                       help='设备ID (默认: terminal_001)')
    parser.add_argument('--mode', '-m', 
                       choices=['continuous', 'single'], 
                       default='continuous',
                       help='录音模式: continuous(连续) 或 single(单次) (默认: continuous)')
    parser.add_argument('--endpoint', 
                       default="/uploads", 
                       help='上传API路径 (默认: /uploads)')
    
    args = parser.parse_args()
    
    # 验证参数
    if args.duration <= 0:
        print("❌ 录音时长必须大于0秒")
        sys.exit(1)
    
    if args.interval <= 0:
        print("❌ 录音间隔必须大于0秒")
        sys.exit(1)
    
    # 创建录音器 - 使用arecord进行音频录制而不是PyAudio [[1]](#__1)
    recorder = AudioRecorder(
        server_url=args.server,
        record_seconds=args.duration,
        upload_endpoint=args.endpoint
    )
    recorder.device_id = args.device_id
    
    try:
        if args.mode == 'single':
            recorder.single_recording()
        else:
            recorder.continuous_recording(interval=args.interval)
    except Exception as e:
        print(f"❌ 程序运行错误: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()