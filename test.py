import numpy as np
import matplotlib.pyplot as plt

# 1. 准备数据
np.random.seed(0)
X = 2 * np.random.rand(100, 1)  # 100个随机样本
true_w = 3.5
true_b = 1.2
y = true_w * X + true_b + np.random.randn(100, 1)  # 加一点噪声

# 2. 初始化参数
w = 0.0
b = 0.0
learning_rate = 0.1
epochs = 20

# 3. 训练
for epoch in range(1000):
    # 计算模型输出
    y_pred = w * X + b

    # 计算损失 (均方误差)
    loss = np.mean((y_pred - y) ** 2)

    # 计算梯度
    dw = np.mean(2 * (y_pred - y) * X)
    db = np.mean(2 * (y_pred - y))

    # 更新参数
    w -= learning_rate * dw
    b -= learning_rate * db

    if (epoch + 1) % 5 == 0:
        print(f"Epoch {epoch + 1}: w = {w:.4f}, b = {b:.4f}, loss = {loss:.4f}")

# 4. 结果可视化
plt.scatter(X, y, label='Data')
plt.plot(X, w * X + b, color='red', label='Fitted line')
plt.legend()
plt.show()