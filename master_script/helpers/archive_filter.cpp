#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <unordered_set>
#include <chrono>
// Byte-preserving TSV filter. Bounded memory, long lines supported, no parsing of values.
int main(int argc,char** argv){
 if(argc!=5 && argc!=6){std::cerr<<"usage: archive_filter input|- output prefixes|ids selection-file\n";return 2;}
 bool prefix=std::string(argv[3])=="prefixes";bool allowed[65536]={};
 std::unordered_set<std::string> keys;std::ifstream k(argv[4]);std::string line;
 while(std::getline(k,line)){if(!line.empty()&&line.back()=='\r')line.pop_back();if(line.empty())continue;keys.insert(line);if(line.size()==2)allowed[((unsigned char)line[0])*256+(unsigned char)line[1]]=true;}
 if(keys.empty())return 3;
 const bool extra_entities=prefix && keys.size()>2 && std::string(argv[1]).find("Entities.txt")!=std::string::npos;
 FILE* in=std::string(argv[1])=="-"?stdin:fopen(argv[1],"rb");FILE* out=fopen(argv[2],"wb");if(!in||!out)return 4;
 FILE* guo = argc==6 ? fopen(argv[5],"wb") : nullptr;
 if(argc==6 && !guo)return 6;
 if(guo)fputs("bvd\tguo\n",guo);
 std::string last_pair;
 setvbuf(in,nullptr,_IOFBF,1024*1024);setvbuf(out,nullptr,_IOFBF,1024*1024);
 unsigned long long rows=0,kept=0,bytes=0;bool first=true;auto t=std::chrono::steady_clock::now();
 auto process=[&](const char* p,size_t n,bool newline){
  bytes+=n+(newline?1:0);
  bool take=first;
  if(first)first=false;
  else {++rows;
  if(prefix){
   take=n>=2&&allowed[((unsigned char)p[0])*256+(unsigned char)p[1]];
   if(!take && extra_entities){const char* te=(const char*)memchr(p,'\t',n);take=keys.count(std::string(p,te?te-p:n));}
  } else {const char* end=(const char*)memchr(p,'\t',n);take=keys.count(std::string(p,end?end-p:n));}
  if(take)++kept;}
  if(guo && rows>0){
   const char* fields[15];size_t lens[14];fields[0]=p;int nf=0;
   for(int j=0;j<14;j++){const char* t=(const char*)memchr(fields[j],'\t',p+n-fields[j]);if(!t)break;lens[j]=t-fields[j];fields[j+1]=t+1;nf++;}
   if(nf>=14 && lens[13]>0){
    std::string date(fields[8],lens[8]);
    if(date.size()!=8 || date<="20211231"){
     std::string pair(fields[0],lens[0]);pair+='\t';pair.append(fields[13],lens[13]);
     if(pair!=last_pair){fwrite(pair.data(),1,pair.size(),guo);fputc('\n',guo);last_pair=pair;}
    }
   }
  }
  if(take){fwrite(p,1,n,out);if(newline)fputc('\n',out);}
  if(rows>0&&rows%5000000==0){double sec=std::chrono::duration<double>(std::chrono::steady_clock::now()-t).count();std::cerr<<"rows="<<rows<<" kept="<<kept<<" GB="<<bytes/1e9<<" seconds="<<sec<<std::endl;}
 };
 std::vector<char> buffer(8*1024*1024);std::string carry;size_t n;
 while((n=fread(buffer.data(),1,buffer.size(),in))>0){
  const char* pos=buffer.data();const char* end=pos+n;
  while(pos<end){const char* nl=(const char*)memchr(pos,'\n',end-pos);if(!nl){carry.append(pos,end-pos);break;}
   if(carry.empty())process(pos,nl-pos,true);else{carry.append(pos,nl-pos);process(carry.data(),carry.size(),true);carry.clear();}pos=nl+1;}
 }
 if(!carry.empty())process(carry.data(),carry.size(),false);
 bool bad=ferror(in)||ferror(out);if(fclose(out)!=0)bad=true;
 if(guo && (ferror(guo)||fclose(guo)!=0))bad=true;
 if(bad)return 5;
 std::cerr<<"COMPLETE rows="<<rows<<" kept="<<kept<<" bytes="<<bytes<<std::endl;
}
