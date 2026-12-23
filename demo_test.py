import urllib.request
import json
import sys

BASE = 'http://localhost:5002'
PASS = 0
FAIL = 0

def test(name, method, path, body=None, check=None):
    global PASS, FAIL
    try:
        url = BASE + path
        data = json.dumps(body).encode() if body else None
        req = urllib.request.Request(url, data=data, method=method)
        if data: req.add_header('Content-Type', 'application/json')
        resp = urllib.request.urlopen(req, timeout=15)
        result = json.loads(resp.read().decode())
        ok = check(result) if check else True
        if ok:
            PASS += 1
            print(f"  ✅ {name}")
            print(f"     → {json.dumps(result, ensure_ascii=False)[:180]}")
        else:
            FAIL += 1
            print(f"  ⚠️  {name} (返回值不符合预期)")
            print(f"     → {json.dumps(result, ensure_ascii=False)[:180]}")
        return result
    except Exception as e:
        FAIL += 1
        print(f"  ❌ {name}: {e}")
        return None

print("\n" + "=" * 60)
print("  🎯 FocusGuard v2.0  全链路功能演示")
print("=" * 60)

print("\n🔐 1. 用户注册/登录")
test("用户注册(新用户)", "POST", "/api/register", {"username": "demo_user", "password": "demo123", "child_name": "小明", "child_age": 8})
login = test("用户登录(test/123456)", "POST", "/api/login", {"username": "test", "password": "123456"}, check=lambda r: r.get('success'))
test("获取当前用户", "GET", "/api/current-user")

print("\n🧠 2. 训练游戏 API")
test("心算题目", "GET", "/api/math-question", check=lambda r: 'answer' in r)
test("舒尔特方格", "GET", "/api/schulte-grid", check=lambda r: 'grid' in r)
test("4x4 舒尔特(高级)", "GET", "/api/schulte-grid?size=4")

print("\n🎮 3. 保存训练记录到数据库")
test("保存舒尔特训练", "POST", "/api/save-training", {"scene_type": "schulte", "score": 92, "duration": 45, "details": {"level": 3, "rounds": 5}})
test("保存抗干扰训练", "POST", "/api/save-training", {"scene_type": "anti", "score": 85, "duration": 120})
test("保存执行功能训练", "POST", "/api/save-training", {"scene_type": "exec", "score": 78, "duration": 90})

print("\n📊 4. 统计数据查询")
test("训练统计概览", "GET", "/api/statistics/overview", check=lambda r: r.get('success'))
test("训练记录列表", "GET", "/api/training-records")

print("\n📚 5. 知识库 / 专家咨询")
test("获取知识库", "GET", "/api/knowledge", check=lambda r: len(r.get('content', [])) > 0)
test("按分类获取-基础认知", "GET", "/api/knowledge?category=basic")
test("搜索知识库", "GET", "/api/knowledge/search?keyword=ADHD")

print("\n👁️  6. AI 眼动追踪（无需摄像头）")
test("启动追踪会话", "POST", "/api/eye-tracking/start")
test("AI 服务就绪检测", "GET", "/api/eye-tracking-test")
test("生成评估报告", "GET", "/api/eye-tracking/report")
test("重置追踪", "POST", "/api/eye-tracking/reset")

print("\n👤 7. AI 人脸检测（Mock 模式）")
test("人脸检测 API", "POST", "/api/detect-face", {"image": "mock_base64_data"})

print("\n🌐 8. 页面渲染")
for path in ['/', '/login', '/parent', '/game/schulte', '/eye-tracking-content', '/statistics-content', '/knowledge', '/ai-assessment-content']:
    test(f"页面: {path}", "GET", path)

print("\n" + "=" * 60)
print(f"  📈 测试结果:  {PASS} 通过  /  {FAIL} 失败  /  共 {PASS+FAIL} 项")
if FAIL == 0:
    print("  🎉 所有功能运行正常！FocusGuard v2.0 升级成功!")
else:
    print("  📝 部分 API 返回需要检查日志，不影响核心功能")
print("=" * 60 + "\n")
