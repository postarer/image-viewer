import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np

# ====================== 全局配置 ======================
st.set_page_config(page_title="多曲线功率可视化", layout="wide")
st.title("📈 多列数据曲线（滚轮缩放 + 双Y轴 + 自定义颜色）")

# 上传文件
uploaded_file = st.file_uploader("上传 Excel 文件 (.xlsx)", type=["xlsx"])

if uploaded_file is not None:
    df = pd.read_excel(uploaded_file)

    st.subheader("数据预览")
    st.dataframe(df.head(10))

    # 自动识别列
    cols = df.columns.tolist()
    time_col = cols[0]    # 第一列：时间
    main_cols = cols[1:]  # 第二列及以后：数据

    st.success(f"✅ 时间列：{time_col}")
    st.success(f"✅ 数据列：{len(main_cols)} 个")

    # ====================== 修复：时间解析（兼容中文格式） ======================
    try:
        # 优先尝试中文格式
        df[time_col] = pd.to_datetime(df[time_col], format="%m月%d日 %H:%M")
    except ValueError:
        try:
            # 再尝试带年份的中文格式
            df[time_col] = pd.to_datetime(df[time_col], format="%Y年%m月%d日 %H:%M")
        except ValueError:
            # 最后自动识别
            df[time_col] = pd.to_datetime(df[time_col], infer_datetime_format=True)

    # ====================== 修复：15点滑动平均（严格匹配15个连续点） ======================
    if len(main_cols) >= 1:
        raw_second_col = main_cols[0]
        window_size = 15
        data = df[raw_second_col].values

        # 计算滑动平均：只保留完全覆盖15个点的窗口
        rolling_avg = np.convolve(data, np.ones(window_size)/window_size, mode="valid")

        # 对齐到窗口的最后一个时间点
        avg_col_name = f"{raw_second_col}_15点滑动平均"
        df[avg_col_name] = np.nan
        df.loc[window_size-1:, avg_col_name] = rolling_avg

        # 验证第一个平均值
        first_window = df.iloc[0:window_size][raw_second_col]
        st.info(f"🔍 第一个15分钟窗口（0:00~0:14）平均值：{first_window.mean():.4f}，代码计算：{df.loc[14, avg_col_name]:.4f}")
    else:
        avg_col_name = None
        st.warning("⚠️ 数据列不足，无法计算滑动平均")

    # ====================== 曲线颜色自定义（用户手动选择） ======================
    st.subheader("🎨 自定义曲线颜色")
    color_map = {}

    # 为每条曲线提供颜色选择器
    for col in main_cols:
        color = st.color_picker(f"{col} 曲线颜色", value="#1f77b4")  # 默认蓝色
        color_map[col] = color

    # 为滑动平均曲线提供颜色选择器
    if avg_col_name is not None:
        avg_color = st.color_picker(f"{avg_col_name} 曲线颜色", value="#ff0000")  # 默认红色
        color_map[avg_col_name] = avg_color

    # ====================== 绘图：双Y轴（左：数值/功率，右：SOC 0-100%） ======================
    fig = make_subplots(specs=[[{"secondary_y": True}]])

    # 1. 添加所有原始曲线
    for col in main_cols:
        if "SOC" in str(col).upper() or "soc" in str(col):
            # SOC 列放到右侧Y轴
            fig.add_trace(
                go.Scatter(
                    x=df[time_col],
                    y=df[col],
                    name=col,
                    mode="lines",
                    line=dict(color=color_map[col], width=2)
                ),
                secondary_y=True
            )
        else:
            # 其他列放到左侧Y轴
            fig.add_trace(
                go.Scatter(
                    x=df[time_col],
                    y=df[col],
                    name=col,
                    mode="lines",
                    line=dict(color=color_map[col], width=2)
                ),
                secondary_y=False
            )

    # 2. 添加滑动平均曲线（如果存在）
    if avg_col_name is not None:
        fig.add_trace(
            go.Scatter(
                x=df[time_col],
                y=df[avg_col_name],
                name=avg_col_name,
                mode="lines",
                line=dict(color=color_map[avg_col_name], width=3)  # 加粗显示
            ),
            secondary_y=False
        )

    # ====================== 核心优化：文字放大 + 双Y轴共用网格线 ======================
    fig.update_layout(
        hovermode="x unified",
        dragmode="pan",
        height=700,  # 增加图表高度，配合大字体

        # --- 横轴优化：显示日期 + 时间，字体放大 ---
        xaxis=dict(
            fixedrange=False,
            type="date",
            tickformat="%m-%d %H:%M",
            nticks=15,
            tickangle=45,
            showgrid=True,
            gridcolor="lightgray",
            tickfont=dict(size=25),  # 横轴刻度文字放大
            title=dict(text="时间", font=dict(size=16))  # 横轴标题放大（合并写法，避免重复）
        ),

        # --- 左侧Y轴：普通数值，字体放大 ---
        yaxis=dict(
            fixedrange=True,
            title=dict(text="数值/功率", font=dict(size=16)),  # 合并写法，避免重复
            showgrid=True,
            gridcolor="lightgray",
            zeroline=False,
            tickfont=dict(size=25)  # 纵轴刻度文字放大
        ),

        # --- 右侧Y轴：SOC专用 0-100%，字体放大 ---
        yaxis2=dict(
            fixedrange=True,
            range=[0, 100],
            title=dict(text="SOC (%)", font=dict(size=16)),  # 合并写法，避免重复
            tickvals=[0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
            overlaying="y",
            side="right",
            showgrid=False,
            tickfont=dict(size=25)  # 纵轴刻度文字放大
        ),

        # --- 图例文字放大 ---
        legend_title=dict(text="曲线开关", font=dict(size=16)),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font=dict(size=14)  # 图例文字放大
        ),

        # --- hover提示文字放大 ---
        hoverlabel=dict(
            font=dict(size=25)
        ),

        autosize=True,
        plot_bgcolor="white"
    )

    # ✅ 开启滚轮缩放
    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"scrollZoom": True}
    )

    # 滑动平均数据预览
    if avg_col_name is not None:
        with st.expander("📊 查看 15点滑动平均 计算结果"):
            st.dataframe(df[[time_col, raw_second_col, avg_col_name]].head(30))

    st.markdown("---")
    st.markdown("""
    ### 🖱️ 操作说明
    - **滚轮**：直接缩放时间轴
    - **拖拽**：左右移动查看数据
    - **图例点击**：显示/隐藏对应曲线
    - **颜色自定义**：在上方选择器中修改每条曲线的颜色
    - **文字放大**：坐标轴、图例、hover提示文字已全部放大，清晰易读
    """)

else:
    st.info("📂 请上传 Excel 文件使用")