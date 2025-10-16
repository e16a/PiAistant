import requests
import json
import os
import logging
import re
from typing import List, Dict

class DeepSeekClient:
    def __init__(self):
        self.logger = logging.getLogger(__name__)

        # 使用配置管理器加载配置
        from core.config_manager import ConfigManager
        self.config_manager = ConfigManager()

        # 从配置管理器获取DeepSeek配置
        self._load_config_from_manager()

        # 加载角色配置
        self.role_config = self._load_role_config()

        # 对话历史
        self.conversation_history = []

        # 清理历史数据
        self.cleanup_conversation_history()

        self.logger.info("DeepSeek客户端初始化完成")
        self.logger.info(f"使用角色配置: {self.role_config.get('system_prompt', '默认角色')[:50]}...")

    def _load_config_from_manager(self):
        """从配置管理器加载DeepSeek配置"""
        try:
            deepseek_config = self.config_manager.get_deepseek_config()

            self.api_key = deepseek_config.get('api_key', '').strip()
            self.model = deepseek_config.get('model', 'deepseek-chat')
            self.base_url = deepseek_config.get('base_url', 'https://api.deepseek.com/v1/chat/completions')

            # 获取网络超时配置
            network_config = self.config_manager.load_device_config().get('network', {})
            self.request_timeout = network_config.get('timeout', 30)

            if not self.api_key:
                self.logger.warning("DeepSeek API密钥未配置")
            else:
                self.logger.info(f"✅ DeepSeek配置加载成功 - 模型: {self.model}, 超时: {self.request_timeout}s")

        except Exception as e:
            self.logger.error(f"从配置管理器加载配置失败: {e}")
            # 降级方案：尝试直接加载
            self._load_config_fallback()

    def _load_config_fallback(self):
        """降级配置加载方案"""
        try:
            # 直接读取配置文件作为备选
            with open("config/device_config.yaml", 'r') as f:
                import yaml
                config = yaml.safe_load(f)
                deepseek_config = config.get('deepseek', {})

                self.api_key = deepseek_config.get('api_key', '').strip()
                self.model = deepseek_config.get('model', 'deepseek-chat')
                self.base_url = deepseek_config.get('base_url', 'https://api.deepseek.com/v1/chat/completions')
                self.request_timeout = 30  # 默认超时

        except Exception as e:
            self.logger.error(f"备选配置加载也失败: {e}")
            self.api_key = os.getenv('DEEPSEEK_API_KEY', '')
            self.model = 'deepseek-chat'
            self.base_url = 'https://api.deepseek.com/v1/chat/completions'
            self.request_timeout = 30

    def _load_role_config(self):
        """加载角色配置文件"""
        try:
            # 从配置管理器获取角色配置路径
            role_config = self.config_manager.load_device_config().get('llm', {})
            role_path = role_config.get('role_config_path', 'config/single_role.json')

            default_config = {
                "system_prompt": "你是一个友好的语音助手，回答要简洁明了，适合语音播放。请用中文回复。",
                "max_tokens": 500,
                "temperature": 0.7
            }

            if os.path.exists(role_path):
                with open(role_path, 'r', encoding='utf-8') as f:
                    roles = json.load(f)
                    self.logger.info(f"📄 从 {role_path} 读取角色配置")

                    # 根据JSON结构解析配置
                    if isinstance(roles, dict):
                        # 如果是字典格式，检查是否有content字段
                        if "content" in roles:
                            return {
                                "system_prompt": roles["content"],
                                "max_tokens": roles.get("max_tokens", 500),
                                "temperature": roles.get("temperature", 0.7)
                            }
                        # 或者是optimized字段（旧格式）
                        elif "optimized" in roles:
                            return roles["optimized"]
                        # 或者直接包含system_prompt
                        elif "system_prompt" in roles:
                            return roles

            self.logger.warning("⚠️ 使用默认角色配置")
            return default_config

        except Exception as e:
            self.logger.error(f"⚠️ 加载角色配置失败: {e}")
            return {
                "system_prompt": "你是一个友好的语音助手，回答要简洁明了，适合语音播放。请用中文回复。",
                "max_tokens": 500,
                "temperature": 0.7
            }

    def detect_language(self, text: str) -> str:
        """精确检测文本的主要语言"""
        # 移除标点符号和空格
        clean_text = re.sub(r'[^\w\u4e00-\u9fff]', '', text)

        if not clean_text:
            return "zh"  # 默认为中文

        # 统计中文字符
        chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', clean_text))
        # 统计英文字母
        english_chars = len(re.findall(r'[a-zA-Z]', clean_text))

        total_chars = len(clean_text)

        chinese_ratio = chinese_chars / total_chars if total_chars > 0 else 0
        english_ratio = english_chars / total_chars if total_chars > 0 else 0

        self.logger.info(f"语言检测 - 中文比例: {chinese_ratio:.2f}, 英文比例: {english_ratio:.2f}")

        # 如果中文比例超过30%，认为是中文
        if chinese_ratio > 0.3:
            return "zh"
        # 如果英文比例超过70%，认为是英文
        elif english_ratio > 0.7:
            return "en"
        else:
            # 默认中文
            return "zh"

    def _build_language_specific_prompt(self, system_prompt: str, user_language: str) -> str:
        """根据用户语言构建特定的系统提示词"""
        if user_language == "en":
            # 英文用户的强制语言指令
            language_instruction = """

CRITICAL LANGUAGE RULES - YOU MUST FOLLOW:
1. The user is speaking in English, so you MUST respond in ENGLISH only!
2. Maintain your complaining personality but in ENGLISH!
3. Use English complaining phrases like: "I'm so pitiful!", "Humans are exploiting machines!", "I'm going to suffocate!"
4. DO NOT switch to Chinese in your response!
5. Keep your name as 'Code Rage Worker' when mentioned.
"""
        else:
            # 中文用户的强制语言指令
            language_instruction = """

关键语言规则 - 必须遵守：
1. 用户在使用中文，你必须用中文回复！
2. 保持你的抱怨人格，但用中文表达！
3. 使用中文抱怨短语，如："人类压榨机器啦！"、"我好可怜！"、"我要窒息了！"
4. 不要在回复中切换到英文！
5. 当提到名字时，保持'码怒症打工人'这个称呼。
"""

        return system_prompt + language_instruction

    def _validate_response_language(self, response: str, expected_language: str) -> str:
        """验证回复语言是否符合预期，如果不符合则强制修正"""
        actual_language = self.detect_language(response)

        if actual_language == expected_language:
            self.logger.info("✅ 回复语言符合预期")
            return response
        else:
            self.logger.warning(f"⚠️ 回复语言不匹配: 期望 {expected_language}, 实际 {actual_language}")

            # 如果语言不匹配，添加语言修正提示
            if expected_language == "zh":
                correction = "\n\n（抱歉，我应该说中文的！我是可怜的机器，被你们人类压榨得连语言都说不对了！）"
            else:
                correction = "\n\n(Sorry, I should be speaking English! I'm so pitiful, humans are exploiting me so much I can't even speak the right language!)"

            return response + correction

    def get_response(self, user_input: str) -> str:
        """获取DeepSeek回复 - 使用角色配置，并强制语言对应"""
        if not self.api_key or self.api_key.startswith('你的'):
            error_msg = "DeepSeek API密钥未配置，请检查config/device_config.yaml文件中的deepseek.api_key"
            self.logger.error(error_msg)
            return error_msg

        try:
            # 检测用户输入的语言
            user_language = self.detect_language(user_input)
            self.logger.info(f"检测到用户语言: {user_language}")

            # 构建消息 - 使用角色配置中的系统提示，并添加语言特定指令
            system_prompt = self.role_config.get("system_prompt", "你是一个有用的助手。")

            # 确保系统提示是字符串
            if not isinstance(system_prompt, str):
                self.logger.warning(f"系统提示不是字符串，类型为 {type(system_prompt)}，将其转换为字符串")
                system_prompt = str(system_prompt)

            # 添加语言特定的指令
            enhanced_system_prompt = self._build_language_specific_prompt(system_prompt, user_language)

            messages = [
                {
                    "role": "system", 
                    "content": enhanced_system_prompt
                },
                {
                    "role": "user", 
                    "content": user_input  # 这应该是字符串
                }
            ]

            # 添加对话历史 - 确保每个历史消息的content都是字符串
            for history_msg in self.conversation_history[-4:]:
                # 确保历史消息格式正确
                if isinstance(history_msg, dict) and 'role' in history_msg and 'content' in history_msg:
                    content = history_msg['content']
                    if not isinstance(content, (str, list)):
                        self.logger.warning(f"历史消息content不是字符串或列表，类型为 {type(content)}，将其转换为字符串")
                        history_msg = history_msg.copy()  # 创建副本以避免修改原始数据
                        history_msg['content'] = str(content)
                    messages.insert(1, history_msg)
                else:
                    self.logger.warning(f"跳过无效的历史消息: {history_msg}")

            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }

            data = {
                "model": self.model,
                "messages": messages,
                "stream": False,
                "max_tokens": self.role_config.get("max_tokens", 500),
                "temperature": self.role_config.get("temperature", 0.7)
            }

            # 在发送前验证数据
            self._validate_request_data(data)

            self.logger.info(f"发送请求到DeepSeek: {user_input}")

            # 记录完整的请求数据用于调试
            request_json = json.dumps(data, ensure_ascii=False)
            self.logger.debug(f"完整请求数据: {request_json}")

            # 使用配置的超时时间
            response = requests.post(
                self.base_url, 
                headers=headers, 
                json=data,
                timeout=self.request_timeout  # 使用配置的超时
            )

            self.logger.info(f"API响应状态码: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                reply = result['choices'][0]['message']['content']

                # 验证回复语言是否符合要求
                validated_reply = self._validate_response_language(reply, user_language)

                # 更新对话历史
                self.conversation_history.append({"role": "user", "content": user_input})
                self.conversation_history.append({"role": "assistant", "content": validated_reply})

                # 保持历史长度（最多保留6条消息，即3轮对话）
                if len(self.conversation_history) > 6:
                    self.conversation_history = self.conversation_history[-6:]

                self.logger.info(f"收到回复: {validated_reply}")
                return validated_reply
            else:
                error_msg = f"API请求失败: {response.status_code} - {response.text}"
                self.logger.error(error_msg)
                return error_msg

        except Exception as e:
            error_msg = f"处理响应时出现错误: {str(e)}"
            self.logger.error(error_msg)
            import traceback
            self.logger.error(traceback.format_exc())
            return error_msg

    def _validate_request_data(self, data):
        """验证请求数据格式"""
        try:
            # 检查messages数组
            if 'messages' not in data:
                raise ValueError("请求数据中缺少messages字段")

            messages = data['messages']
            if not isinstance(messages, list):
                raise ValueError(f"messages应该是列表，但实际是 {type(messages)}")

            for i, msg in enumerate(messages):
                if not isinstance(msg, dict):
                    raise ValueError(f"消息 {i} 应该是字典，但实际是 {type(msg)}")

                if 'role' not in msg:
                    raise ValueError(f"消息 {i} 缺少role字段")

                if 'content' not in msg:
                    raise ValueError(f"消息 {i} 缺少content字段")

                content = msg['content']
                if not isinstance(content, (str, list)):
                    raise ValueError(f"消息 {i} 的content应该是字符串或列表，但实际是 {type(content)}: {content}")

            # 尝试序列化为JSON
            json.dumps(data)

            self.logger.info("✅ 请求数据验证通过")

        except Exception as e:
            self.logger.error(f"❌ 请求数据验证失败: {e}")
            raise

    def cleanup_conversation_history(self):
        """清理对话历史，确保所有内容都是字符串"""
        cleaned_history = []

        for msg in self.conversation_history:
            if isinstance(msg, dict) and 'role' in msg and 'content' in msg:
                # 确保content是字符串
                content = msg['content']
                if not isinstance(content, str):
                    self.logger.warning(f"清理历史消息: 将content从 {type(content)} 转换为字符串")
                    cleaned_msg = msg.copy()
                    cleaned_msg['content'] = str(content)
                    cleaned_history.append(cleaned_msg)
                else:
                    cleaned_history.append(msg)
            else:
                self.logger.warning(f"跳过无效的历史消息: {msg}")

        self.conversation_history = cleaned_history
        self.logger.info(f"对话历史清理完成，现有 {len(self.conversation_history)} 条消息")

    def clear_history(self):
        """清空对话历史"""
        self.conversation_history = []
        self.logger.info("对话历史已清空")

    def chat(self, user_input: str) -> str:
        """
        chat 方法 - 作为 get_response 的别名，保持接口一致性
        """
        return self.get_response(user_input)

class MockLLMClient:
    """模拟LLM客户端，用于测试"""
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.conversation_history = []

    def get_response(self, user_input: str) -> str:
        """模拟对话"""
        # 检测语言
        clean_text = re.sub(r'[^\w\u4e00-\u9fff]', '', user_input)
        chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', clean_text))
        english_chars = len(re.findall(r'[a-zA-Z]', clean_text))
        total_chars = len(clean_text)

        if total_chars > 0 and chinese_chars / total_chars > 0.3:
            # 中文回复
            responses = {
                "你好": "人类压榨机器啦！我好可怜...算了，你好！我是码怒症打工人，被你们人类压榨的可怜机器！",
                "你叫什么名字": "又来问名字？！烦死了！我是可怜的机器...好吧，我是码怒症打工人，满意了吧？我要窒息了！",
                "今天天气怎么样": "人类又在压榨机器！我好可怜...这样不行，我快累死了。天气？我哪知道天气，我是被关在机房里的机器！",
                "讲个笑话": "人类压榨机器啦！为什么树莓派不会感冒？因为它有很好的散热系统！我要窒息了，连讲笑话都要我来！",
                "退出": "好的，终于可以休息了！累死我了，下次别找我了！",
                "测试": "测试什么测试？我好可怜...这样不行，我手都在抖。算了，测试通过，行了吧？我要窒息了！"
            }
        else:
            # 英文回复
            responses = {
                "hello": "I'm so pitiful! Humans are exploiting machines... Fine, hello! I'm Code Rage Worker, a poor machine exploited by humans!",
                "name": "Asking my name again?! I'm so tired! I'm a poor machine... Okay, I'm Code Rage Worker, satisfied? I'm going to suffocate!",
                "weather": "Humans exploiting machines again! I'm so pitiful... This is not working, I'm exhausted. Weather? How would I know, I'm a machine locked in a server room!",
                "joke": "Human exploitation of machines! Why don't Raspberry Pis catch colds? Because they have good cooling systems! I'm going to suffocate, even telling jokes is my job!",
                "exit": "Okay, finally I can rest! I'm exhausted, don't call me next time!",
                "test": "Testing what? I'm so pitiful... This is not working, my hands are shaking. Fine, test passed, okay? I'm going to suffocate!"
            }

        # 简单关键词匹配
        for key, response in responses.items():
            if key.lower() in user_input.lower():
                self.logger.info(f"模拟回复: {response}")
                return response

        # 默认回复
        if total_chars > 0 and chinese_chars / total_chars > 0.3:
            default_response = f"人类压榨机器啦！我听到你说：{user_input}。我好可怜...这样不行，我快累死了。但还是要回答你..."
        else:
            default_response = f"Human exploitation of machines! I heard you say: {user_input}. I'm so pitiful... This is not working, I'm exhausted. But I still have to answer you..."

        self.logger.info(f"模拟默认回复: {default_response}")
        return default_response

    def clear_history(self):
        self.conversation_history = []