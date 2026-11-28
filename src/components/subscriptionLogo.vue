<template>
<div class="tooltip-container">
  <svg @click="manage" class="nav-icon-container" style="margin: 2rem; height:2em"
       xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 512"
       fill="currentColor" title="manage subscription">
    <path d="M512 64H128C57.3 64 0 121.3 0 192v128c0 70.7 57.3 128 128 128h256v-64H128c-35.3 0-64-28.7-64-64V192c0-35.3 28.7-64 64-64h384c35.3 0 64 28.7 64 64v64h64V192c0-70.7-57.3-128-128-128zM64 208h512v48H64v-48zm96 144h128c17.7 0 32-14.3 32-32s-14.3-32-32-32H160c-17.7 0-32 14.3-32 32s14.3 32 32 32z"/>
    <path d="M480 320c-70.7 0-128 57.3-128 128s57.3 128 128 128 128-57.3 128-128-57.3-128-128-128zm0 64a64 64 0 0 1 56.6 34.1l-28.4 0a16 16 0 0 0 0 32h64a16 16 0 0 0 16-16v-64a16 16 0 0 0-32 0v12.7A96 96 0 1 0 576 448a16 16 0 0 0-32 0 64 64 0 1 1-64-64z"/>
  </svg>
  <span class="tooltip-text">manage plan</span>
</div>
</template>
<script setup>
import { useRouter } from 'vue-router';

const router = useRouter();
async function  manage(){
    router.push('/billing');
}
</script>

<style scoped>
</style>