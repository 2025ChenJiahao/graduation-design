const api = require('../../lib/api')
const skills = [
  {key:'workflow', title:'工作站操作', ask:'如何在工作站导入 CTA 序列？'},
  {key:'imaging', title:'影像知识', ask:'CTA 切片如何组成三维体数据？'},
  {key:'research', title:'研究流程', ask:'基础候选和训练模型有什么区别？'},
  {key:'review', title:'复核指南', ask:'如何在手机上查看报告和重建预览？'}
]
Page({
  data: { skills, skill:'workflow', question:'', messages:[], busy:false, offline:false, error:'' },
  onLoad() { wx.hideShareMenu(); this.serial = 0 },
  onShow() {
    const user=api.user()
    if (!user) return wx.reLaunch({url:'/pages/login/index'})
    this.visible=true
    this.setData({ offline:user.role==='demo' })
  },
  onHide() { this.visible=false; this.serial++; this.setData({busy:false,messages:[],question:'',error:''}) },
  onUnload() { this.visible=false; this.serial++ },
  chooseSkill(event) {
    if(this.data.busy) return
    this.setData({skill:event.currentTarget.dataset.skill})
  },
  type(event) { this.setData({question:event.detail.value,error:''}) },
  example(event) {
    if(this.data.busy) return
    const item=skills.find(s=>s.key===event.currentTarget.dataset.skill)
    if(item) this.setData({skill:item.key,question:item.ask},()=>this.send())
  },
  async send() {
    const question=this.data.question.trim()
    if(!question || this.data.busy) return
    const serial=++this.serial,owner=api.user()
    const active=()=>this.visible && serial===this.serial && owner===api.user()
    const messages=this.data.messages.slice(-10).concat([{role:'you',text:question,key:'you'+serial}])
    this.setData({messages,question:'',busy:true,error:''})
    try {
      const reply=await api.companion(question,this.data.skill)
      if(active()) this.setData({messages:messages.concat([{role:'bot',text:reply.answer,source:reply.source,key:'bot'+serial}])})
    } catch(err) {
      if(active()) this.setData({error:err.message,question})
    } finally {
      if(active()) this.setData({busy:false})
    }
  }
})
