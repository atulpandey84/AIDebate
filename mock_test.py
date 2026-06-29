`mock_test.py`
```python
import unittest
from unittest.mock import MagicMock, patch
import sys
import os

# Mock the library before importing the script
sys.modules['openai'] = MagicMock()

import debate

class TestDebateScript(unittest.TestCase):
    @patch('debate.OpenAI')
    @patch('os.getenv')
    @patch('builtins.print')
    def test_debate_flow(self, mock_print, mock_getenv, mock_openai_class):
        # Setup mocks
        def getenv_side_effect(name, default=None):
            if name in ["NVIDIA_API_KEY_1", "NVIDIA_API_KEY_2"]:
                return "fake-key"
            return default
        mock_getenv.side_effect = getenv_side_effect
        
        mock_client1 = MagicMock()
        mock_client2 = MagicMock()
        mock_openai_class.side_effect = [mock_client1, mock_client2]
        
        # Mock responses
        mock_resp1 = MagicMock()
        mock_resp1.choices[0].message.content = "Model 1 argument"
        mock_resp1.choices[0].message.reasoning_content = "Thinking hard"
        
        mock_resp2 = MagicMock()
        mock_resp2.choices[0].message.content = "Model 2 argument"
        
        mock_client1.chat.completions.create.return_value = mock_resp1
        mock_client2.chat.completions.create.return_value = mock_resp2
        
        # Mock sys.argv
        with patch('sys.argv', ['debate.py', '--topic', 'Test Topic', '--turns', '1']):
            debate.main()
            
        # Verify client 1 was called (1 turn + 1 synthesis = 2 calls)
        self.assertEqual(mock_client1.chat.completions.create.call_count, 2)
        
        # Verify client 2 was called (1 turn)
        self.assertEqual(mock_client2.chat.completions.create.call_count, 1)
        
        # Check if print was called with expected phases
        print_calls = [call.args[0] for call in mock_print.call_args_list]
        self.assertTrue(any("Starting Debate" in s for s in print_calls))
        self.assertTrue(any("Turn 1" in s for s in print_calls))
        self.assertTrue(any("[Reasoning]: Thinking hard" in s for s in print_calls))
        self.assertTrue(any("Final Synthesis" in s for s in print_calls))

if __name__ == '__main__':
    unittest.main()
