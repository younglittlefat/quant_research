"""Export the completed17-cohort capital comparison using matplotlib."""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.ticker import FuncFormatter,MaxNLocator
import pandas as pd


def main():
    root=Path(__file__).resolve().parents[1];report=root/'reports/trend-capital-v1'
    frame=pd.read_csv(report/'cohort-metrics.csv')
    assert len(frame)==17 and frame.initial_cash.eq(100000.).all()
    font=FontProperties(fname='C:/Windows/Fonts/msyh.ttc')
    plt.rcParams.update({'font.family':font.get_name(),'axes.unicode_minus':False,'svg.fonttype':'none'})
    figure,axes=plt.subplots(1,3,figsize=(13.5,9.5),sharey=True)
    figure.patch.set_facecolor('#FAFBFC');y=list(range(len(frame)))
    labels=[]
    for row in frame.itertuples():
        name='全历史' if row.window_id=='full_supported' else ('年度'+row.window_id[3:5] if row.window_id.startswith('wf_') else
            ('半年'+row.window_id[-2:] if row.window_id.startswith('nonoverlap') else ('近期A' if row.window_id=='recent_bridge' else '近期B')))
        labels.append(name+'  '+row.start.replace('-','.')+'–'+row.end.replace('-','.'))
    for axis,(title,a,b) in zip(axes,[('年化收益','candidate_annual_return','base_annual_return'),
        ('年化波动 · 越低越好','candidate_volatility','base_volatility'),
        ('最大回撤 · 越低越好','candidate_drawdown','base_drawdown')]):
        axis.set_facecolor('#FAFBFC')
        for i in [0,15,16]:axis.axhspan(i-.48,i+.48,color='#EDF1F5',zorder=0)
        axis.hlines(y,frame[a]*100,frame[b]*100,color='#BFC7D0',linewidth=1.5,zorder=1)
        axis.scatter(frame[b]*100,y,c='#C17723',s=36,label='实际每日部署规则',zorder=3)
        axis.scatter(frame[a]*100,y,c='#184B78',s=44,label='原七资产趋势候选',zorder=4)
        axis.set_title(title,loc='left',fontsize=13,fontweight='bold',pad=22,color='#1D2B3A')
        axis.xaxis.set_major_locator(MaxNLocator(5));axis.xaxis.set_major_formatter(FuncFormatter(lambda v,_:f'{v:g}%'))
        axis.grid(axis='x',color='#DEE3E8',linewidth=.6);axis.set_axisbelow(True)
        axis.tick_params(axis='both',length=0,labelsize=9,pad=8)
        for spine in axis.spines.values():spine.set_visible(False)
    axes[0].set_yticks(y,labels,fontsize=9);axes[0].invert_yaxis();axes[0].set_ylim(16.7,-.7)
    figure.suptitle('10万元空仓起账：17个同 cohort 的收益与风险',x=.03,ha='left',y=.98,fontsize=20,fontweight='bold',color='#1D2B3A')
    figure.text(.03,.938,'每个窗口独立重跑；图示普通路径。原公式、费用、整手规则、数据版本与窗口保持不变。',fontsize=10,color='#526170')
    handles,legend_labels=axes[0].get_legend_handles_labels()
    figure.legend(handles,legend_labels,loc='upper right',bbox_to_anchor=(.985,.935),ncol=2,frameon=False,fontsize=10)
    figure.text(.03,.035,'204个账户含普通、双倍滑点及T+2路径；完整门槛和对照结果见报告。窗口有重叠，历史资金敏感性不构成未来确认。',fontsize=9,color='#526170')
    figure.subplots_adjust(left=.30,right=.975,top=.84,bottom=.09,wspace=.18)
    for suffix in ['png','svg']:figure.savefig(report/('cohort-comparison.'+suffix),dpi=160,facecolor=figure.get_facecolor())
    plt.close(figure)
    print('Exported cohort-comparison.png and cohort-comparison.svg')


if __name__=='__main__':main()
