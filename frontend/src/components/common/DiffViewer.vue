<script setup lang="ts">
import { computed } from 'vue'

/** 极简 unified diff 渲染：按行首符号着色（+ 新增 / - 删除 / @@ 区块）。 */
const props = defineProps<{ diff: string }>()

type Kind = 'add' | 'del' | 'hunk' | 'ctx'

const lines = computed(() =>
  props.diff.split('\n').map((text) => {
    let kind: Kind = 'ctx'
    if (text.startsWith('+')) kind = 'add'
    else if (text.startsWith('-')) kind = 'del'
    else if (text.startsWith('@@')) kind = 'hunk'
    return { text, kind }
  }),
)
</script>

<template>
  <pre class="diff"><code><span v-for="(l, i) in lines" :key="i" :class="`diff-line diff-line--${l.kind}`">{{ l.text || ' ' }}
</span></code></pre>
</template>

<style scoped>
.diff {
  margin: 0;
  background: #fbfcfd;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  overflow: auto;
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.6;
}
.diff-line {
  display: block;
  padding: 0 12px;
  white-space: pre;
}
.diff-line--add {
  background: #e6f4ea;
  color: #14632a;
}
.diff-line--del {
  background: #fce8e8;
  color: #a4232a;
}
.diff-line--hunk {
  background: var(--color-primary-soft);
  color: var(--color-primary);
}
.diff-line--ctx {
  color: var(--color-text-secondary);
}
</style>
