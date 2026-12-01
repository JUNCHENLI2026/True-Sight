<script>
document.addEventListener('DOMContentLoaded', () => {
 const metrics = {
 damage: {label:'分均伤害 · DPM',values:['642','668'],axis:['500','600','700','800'],ranges:[[22,50],[36,40]],title:'数字有高低，证据仍需检验。',text:'区间呈现估计的不确定性。差异是否显著，需要结合差值检验判断。'},
 gold: {label:'分均经济 · GPM',values:['408','416'],axis:['350','390','430','470'],ranges:[[26,44],[36,38]],title:'理解经济，也要理解资源分配。',text:'队伍节奏与资源倾斜会影响分均经济。比较需要控制情境，并检验差值的不确定性。'},
 participation: {label:'参团率 · KP',values:['68%','71%'],axis:['50%','60%','70%','80%'],ranges:[[31,48],[48,37]],title:'参团率，是团队情境中的表现。',text:'位置、打法与队伍击杀规模都会影响参团率。单项指标应与比赛背景共同解读。'}
 };
 document.querySelectorAll('[data-metric]').forEach(button => button.addEventListener('click', () => {
 const metric = metrics[button.dataset.metric];
 document.querySelectorAll('[data-metric]').forEach(tab => {tab.classList.toggle('active',tab===button);tab.setAttribute('aria-pressed',String(tab===button));});
 document.getElementById('metric-label').textContent=metric.label;
 ['a','b'].forEach((player,index) => {
 document.getElementById('value-'+player).textContent=metric.values[index];
 const interval=document.getElementById('interval-'+player);
 interval.style.left=metric.ranges[index][0]+'%';
 interval.style.width=metric.ranges[index][1]+'%';
 interval.title='模拟选手 '+player.toUpperCase()+' · 均值 '+metric.values[index]+' · 95% 置信区间示意';
 });
 document.querySelectorAll('#chart-axis span').forEach((tick,index) => tick.textContent=metric.axis[index]);
 document.getElementById('insight-title').textContent=metric.title;
 document.getElementById('insight-text').textContent=metric.text;
 }));
 document.querySelector('[data-metric="damage"]').click();
});
</script>
