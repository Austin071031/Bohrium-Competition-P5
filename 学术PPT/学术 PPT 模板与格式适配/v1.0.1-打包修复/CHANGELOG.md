# CHANGELOG

## v1.0.1-打包修复

- 相对父版本 v1.0.0-初版（attempt 138687）没有拿掉或缩回任何文件：十个技能文件与父版字节相同。本次唯一改动是重交同一份清洗包，原因是父版评测在平台沙箱执行层超时（execLog：`lbg exec poll failed permanently … sandbox exec failed: ConnectTimedout`，harbor_status=evaluation_error），属平台未评，不是包内容问题。
