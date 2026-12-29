from getpass import getpass
import win32cred
key=getpass('输入新的 DeepSeek API Key（隐藏输入，回车保存）: ').strip()
if not key.startswith('sk-') or len(key)<16:raise SystemExit('格式错误，原凭据未改动')
win32cred.CredWrite(dict(Type=1,TargetName='CircuitBridge/DeepSeek',UserName='CircuitBridge',CredentialBlob=key,Persist=2),0)
print('Windows 凭据已更新')
