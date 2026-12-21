'use strict';
const assert=require('node:assert/strict'),{test}=require('node:test');
const R=require('../assets/reader-pinyin.js');
function rt(ch,py,before='',after=''){
 const ruby='<ruby>'+ch+'<rt>'+py+'</rt></ruby>';
 return (before||after?'<span class="ruby-unit">'+before+ruby+after+'</span>':ruby)+'<wbr>';
}
test('ordinary pinyin keeps opening marks and trailing punctuation in the same wrapping unit',()=>{
 const text='“甲”，乙 （ 丙）… &<丁>、戊';
 assert.equal(R.format(text,'jiǎ yǐ bǐng dīng wù'),
   rt('甲','jiǎ','“','”，')+rt('乙','yǐ')+' '+rt('丙','bǐng','（ ','）…')+
   ' &amp;'+rt('丁','dīng','&lt;','&gt;、')+rt('戊','wù'));
 assert.equal(R.format('甲 ，乙','jiǎ yǐ'),rt('甲','jiǎ','',' ，')+rt('乙','yǐ'));
 assert.equal(R.format('甲。\n（乙）','jiǎ yǐ'),rt('甲','jiǎ','','。')+'\n'+rt('乙','yǐ','（','）'));
 assert.equal(R.format(text,''),'“甲”，乙 （ 丙）… &amp;&lt;丁&gt;、戊');
});
test('single marked gloss overrides one slot only, brackets omitted when prose pinyin off',()=>{
 assert.equal(R.render('是鳖〔biē〕吗','shì bié ma',true,'动物_1:001'),rt('是','shì')+rt('鳖','biē')+rt('吗','ma'));
 assert.equal(R.render('是鳖〔biē〕吗','shì bié ma',false,'动物_1:001'),'是鳖吗');
 assert.equal(R.render('薄〔báo〕','bó',true),rt('薄','báo'));
 assert.equal(R.render('绿〔lǜ〕','lù',true),rt('绿','lǜ'));
 assert.equal(R.render('孩〔ha\u0301i〕','hái',true),rt('孩','ha\u0301i'));
});
test('display handles supplementary Han by code point without consuming the next Basic-Han slot',()=>{
 assert.equal(R.render('𩽾鳖〔biē〕A鳄','bié è',true), '𩽾'+rt('鳖','biē')+'A'+rt('鳄','è'));
 assert.equal(R.render('𩽾〔yīn〕鳖','bié',true),rt('𩽾','yīn')+rt('鳖','bié'));
 assert.equal(R.render('𩽾〔yīn〕鳖','bié',false),'𩽾鳖');
});
test('decline unknown, nested, unstable and mixed literals without normalization',()=>{
 for(const text of [
   '横〔注①〕','甲〔i〕','甲〔Photosynthesis〕','甲〔jīn and note〕','甲〔B〕', '甲〔bing〕',
   '甲〔a123〕','甲〔bé〕','甲〔m̀u〕','甲〔haì〕','甲〔fēng1〕','行〔xíng háng〕',
   '甲〔未闭合鳖〔biē〕','甲〔甲鳖〔biē〕〕','甲、〔jiǎ〕','（鳖）〔biē〕',
   '侏儒〔zhū rú身材矮小的人〕','鳖〔biē〕〔bié〕','𫘝𫘨”〔juétí〕', '乙（yǐ）'
 ]) assert.equal(R.render(text,'jiǎ',false,'动物_2:088'),null,text);
});
test('a recognized span does not move or remove unrelated brackets and safely escapes body text',()=>{
 const s='鳖〔biē〕&<原文>〔引语〕 侏儒〔zhū rú身材矮小的人〕';
 const out=R.render(s,'bié yuán wén yǐn yǔ zhū rú shēn cái ǎi xiǎo de rén',false,'天文_1:004');
 assert.equal(out,'鳖&amp;&lt;原文&gt;〔引语〕 侏儒〔zhū rú身材矮小的人〕');
});
test('exact approved compounds use printed split and tones only with corroborated Basic-Han bases',()=>{
 assert.equal(R.render('玛瑙〔mǎnǎo〕呀','mǎ nǎo ya',true,'动物_1:007'),rt('玛','mǎ')+rt('瑙','nǎo')+rt('呀','ya'));
 assert.equal(R.render('玛瑙〔mǎnǎo〕呀','mǎ nǎo ya',false,'动物_1:007'),'玛瑙呀');
 assert.equal(R.render('蛞蝓〔kuòyú〕','kuò yú',true,'动物_1:012'),rt('蛞','kuò')+rt('蝓','yú'));
 assert.equal(R.render('嘌呤〔piāo lǐng〕','piào líng',true,'化学_2:111'),rt('嘌','piāo')+rt('呤','lǐng'));
 assert.equal(R.render('萎蔫〔wěi niān〕','wēi niān',true,'植物_1:001'),rt('萎','wěi')+rt('蔫','niān'));
 for(const [text,py,id] of [
  ['玛瑙〔mǎnǎo〕','mǎ niǎo','动物_1:007'],
  ['玛瑙〔mǎnǎo〕','mǎ nǎo','动物_1:012'],
  ['石榴〔mǎnǎo〕','mǎ nǎo','动物_1:007'],
  ['玛瑙〔mǎ nǎo〕','mǎ nǎo','动物_1:007'],
  ['蛞，蝓〔kuòyú〕','kuò yú','动物_1:012']
 ]) assert.equal(R.render(text,py,false,id),null,text);
});
test('fullwidth punctuation changes only exact reviewed reader-view anchors',()=>{
 assert.equal(R.render('棰（chuí）子','chuí zǐ',true,'数学_1:105'),rt('棰','chuí')+rt('子','zǐ'));
 assert.equal(R.render('桃蝽（chūn）袭','táo chūn xí',false,'植物_2:131'),'桃蝽袭');
 assert.equal(R.render('棰（chuí）子','chuí zǐ',true,'数学_1:104'),null);
 assert.equal(R.render('银装素裹［guǒ］','yín zhuāng sù guǒ',false,'植物_1:118'),'银装素裹');
 assert.equal(R.render('的裹［guǒ］','de guǒ',false,'植物_1:118'),null);
 assert.equal(R.render('桃蝽（补注）','táo chūn bǔ zhù',true,'植物_2:131'),null);
 assert.equal(R.render('桃蝽（chūn）','táo chùn',true,'植物_2:131'),rt('桃','táo')+rt('蝽','chūn'));
});

test('independently flagged different-base OCR ambiguities keep printed literals and ordinary generated reading',()=>{
 for (const [text,py,id] of [
  ['蛇〔zhà〕','shé','动物_1:006'],['柏〔jiù〕','bǎi','化学_2:074'],['朒（róu）','nǜ','数学_1:056']
 ]) {
  assert.equal(R.render(text,py,true,id),null);
  assert.equal(R.render(text,py,false,id),null);
 }
 assert.equal(R.render('蛇〔zhà〕、鳖〔biē〕','shé bié',true,'动物_1:006'),
  rt('蛇','shé')+'〔zhà〕、'+rt('鳖','biē'));
});

test('the inline printed gloss in the Dongting Lake quotation stays in source and both ruby slots read shāng',()=>{
 const text='浩浩汤〔shāng〕汤，横';
 const py='hào hào shāng shāng héng';
 assert.equal(R.render(text,py,true,'地学_1:125'),rt('浩','hào')+rt('浩','hào')+rt('汤','shāng')+rt('汤','shāng','','，')+rt('横','héng'));
 assert.equal(R.render(text,py,false,'地学_1:125'),'浩浩汤汤，横');
});

test('the Animal II :088 printed gloss covers two quoted supplementary characters without shifting adjacent pinyin',()=>{
 const text='叫“𫘝𫘨”〔juétí〕。和',py='jiào hé',id='动物_2:088';
 assert.equal(R.render(text,py,true,id),rt('叫','jiào')+rt('𫘝','jué','“')+rt('𫘨','tí','','”。')+rt('和','hé'));
 assert.equal(R.render(text,py,false,id),'叫“𫘝𫘨”。和');
 assert.equal(R.render(text,py,true,'动物_2:089'),null);
 for(const literal of ['𫘝𫘨”〔juétí〕','“𫘝𫘨”〔jué tí〕','“𫘨𫘝”〔juétí〕','“𫘝𫘨”〔juétí〕〔juétí〕']) {
   assert.equal(R.render(literal,'',true,id),null);
 }
});

test('Math I :056 retains the printed gloss and suppresses only its conflicting generated slot',()=>{
  const text='𩽾称“盈朒（róu）”，另有朒。',py='chēng yíng nǜ lìng yǒu nǜ',id='数学_1:056';
  assert.equal(R.render(text,py,true,id),
    '𩽾'+rt('称','chēng')+rt('盈','yíng','“')+'朒（róu）”，'+rt('另','lìng')+rt('有','yǒu')+rt('朒','nǜ','','。'));
  assert.equal(R.render(text,py,false,id),text);
  assert.equal(R.render(text,py,true,'数学_1:055'),null);
  assert.equal(R.render('盈朒（róu）','yíng nǜ',true,id),null);
  assert.equal(R.render('“盈朒（nǜ）”','yíng nǜ',true,id),null);
});

test('Animal I :006 suppresses only the quoted proverb slot and preserves ordinary gloss handling',()=>{
  const text='“葡蛇〔zhà〕”、鳖〔biē〕，蛇',py='pú shé bié shé',id='动物_1:006';
  assert.equal(R.render(text,py,true,id),
    rt('葡','pú','“')+'蛇〔zhà〕”、'+rt('鳖','biē','','，')+rt('蛇','shé'));
  assert.equal(R.render(text,py,false,id),'“葡蛇〔zhà〕”、鳖，蛇');
  assert.equal(R.render('葡蛇〔zhà〕','pú shé',true,id),null);
});
